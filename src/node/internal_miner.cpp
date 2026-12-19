// Copyright (c) 2026 The Newcoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#include <node/internal_miner.h>

#include <chain.h>
#include <consensus/merkle.h>
#include <interfaces/mining.h>
#include <node/mining_types.h>
#include <pow.h>
#include <primitives/block.h>
#include <tinyformat.h>
#include <util/signalinterrupt.h>
#include <util/thread.h>
#include <validation.h>

#include <limits>
#include <memory>

namespace node {
//! Rebuild the template at least this often so new mempool transactions get included.
static constexpr auto TEMPLATE_REFRESH{std::chrono::seconds{30}};
//! Check stop/tip/deadline every this many hashes.
static constexpr uint32_t CHECK_INTERVAL{0x10000};

InternalMiner::InternalMiner(ChainstateManager& chainman, interfaces::Mining& mining)
    : m_chainman{chainman}, m_mining{mining} {}

InternalMiner::~InternalMiner()
{
    Stop();
}

void InternalMiner::Start(int threads, const CScript& coinbase_script)
{
    LOCK(m_mutex);
    StopLocked();
    m_stop = false;
    m_hashes = 0;
    m_blocks_found = 0;
    m_start_time = std::chrono::steady_clock::now();
    for (int i = 0; i < threads; ++i) {
        m_threads.emplace_back(&util::TraceThread, strprintf("miner.%d", i),
                               [this, i, threads, coinbase_script] { ThreadLoop(i, threads, coinbase_script); });
    }
}

void InternalMiner::Stop()
{
    LOCK(m_mutex);
    StopLocked();
}

void InternalMiner::StopLocked()
{
    m_stop = true;
    for (auto& thread : m_threads) thread.join();
    m_threads.clear();
}

bool InternalMiner::IsRunning() const
{
    LOCK(m_mutex);
    return !m_threads.empty();
}

int InternalMiner::Threads() const
{
    LOCK(m_mutex);
    return static_cast<int>(m_threads.size());
}

double InternalMiner::HashesPerSecond() const
{
    LOCK(m_mutex);
    if (m_threads.empty()) return 0.0;
    const std::chrono::duration<double> elapsed{std::chrono::steady_clock::now() - m_start_time};
    return elapsed.count() > 0 ? m_hashes / elapsed.count() : 0.0;
}

bool InternalMiner::TipChanged(const uint256& prev_hash) const
{
    LOCK(::cs_main);
    const CBlockIndex* tip{m_chainman.ActiveChain().Tip()};
    return tip == nullptr || tip->GetBlockHash() != prev_hash;
}

void InternalMiner::ThreadLoop(int thread_index, int thread_count, CScript coinbase_script)
{
    const Consensus::Params& consensus{m_chainman.GetConsensus()};
    const uint32_t slice{std::numeric_limits<uint32_t>::max() / static_cast<uint32_t>(thread_count)};
    const uint32_t nonce_begin{slice * static_cast<uint32_t>(thread_index)};
    const uint32_t nonce_end{nonce_begin + slice};

    while (!m_stop && !m_chainman.m_interrupt) {
        BlockCreateOptions options;
        options.coinbase_output_script = coinbase_script;
        std::unique_ptr<interfaces::BlockTemplate> block_template{m_mining.createNewBlock(options, /*cooldown=*/false)};
        if (!block_template) return; // node is shutting down

        CBlock block{block_template->getBlock()};
        block.hashMerkleRoot = BlockMerkleRoot(block);
        const auto deadline{std::chrono::steady_clock::now() + TEMPLATE_REFRESH};

        bool found{false};
        for (uint32_t nonce{nonce_begin}; nonce < nonce_end; ++nonce) {
            block.nNonce = nonce;
            if (CheckProofOfWork(block.GetHash(), block.nBits, consensus)) {
                found = true;
                break;
            }
            if ((nonce - nonce_begin) % CHECK_INTERVAL == CHECK_INTERVAL - 1) {
                m_hashes += CHECK_INTERVAL;
                if (m_stop || m_chainman.m_interrupt || std::chrono::steady_clock::now() > deadline || TipChanged(block.hashPrevBlock)) break;
            }
        }
        if (found) {
            auto shared_block{std::make_shared<const CBlock>(std::move(block))};
            if (m_chainman.ProcessNewBlock(shared_block, /*force_processing=*/true, /*min_pow_checked=*/true, /*new_block=*/nullptr)) {
                ++m_blocks_found;
            }
        }
    }
}
} // namespace node
