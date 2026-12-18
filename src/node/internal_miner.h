// Copyright (c) 2026 The Newcoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#ifndef BITCOIN_NODE_INTERNAL_MINER_H
#define BITCOIN_NODE_INTERNAL_MINER_H

#include <script/script.h>
#include <sync.h>
#include <uint256.h>

#include <atomic>
#include <chrono>
#include <cstdint>
#include <thread>
#include <vector>

class ChainstateManager;
namespace interfaces {
class Mining;
} // namespace interfaces

namespace node {
/** Built-in CPU miner. Each thread scans its own nonce slice of a fresh block template. */
class InternalMiner
{
public:
    InternalMiner(ChainstateManager& chainman, interfaces::Mining& mining);
    ~InternalMiner();

    //! Start mining with the given thread count; stops any running miner first.
    void Start(int threads, const CScript& coinbase_script) EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);
    void Stop() EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);
    bool IsRunning() const EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);
    int Threads() const EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);
    double HashesPerSecond() const EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);
    uint64_t BlocksFound() const { return m_blocks_found; }

private:
    void StopLocked() EXCLUSIVE_LOCKS_REQUIRED(m_mutex);
    void ThreadLoop(int thread_index, int thread_count, CScript coinbase_script);
    bool TipChanged(const uint256& prev_hash) const;

    ChainstateManager& m_chainman;
    interfaces::Mining& m_mining;
    mutable Mutex m_mutex;
    std::vector<std::thread> m_threads GUARDED_BY(m_mutex);
    std::chrono::steady_clock::time_point m_start_time GUARDED_BY(m_mutex);
    std::atomic<bool> m_stop{false};
    std::atomic<uint64_t> m_hashes{0};
    std::atomic<uint64_t> m_blocks_found{0};
};
} // namespace node

#endif // BITCOIN_NODE_INTERNAL_MINER_H
