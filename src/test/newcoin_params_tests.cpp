// Copyright (c) 2026 The Newcoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#include <chainparams.h>
#include <chainparamsbase.h>
#include <clientversion.h>
#include <common/args.h>
#include <key.h>
#include <key_io.h>
#include <script/script.h>
#include <test/util/setup_common.h>
#include <util/chaintype.h>
#include <util/fs_helpers.h>

#include <boost/test/unit_test.hpp>

#include <string>

#if defined(WIN32) || defined(__APPLE__)
static const std::string NEWCOIN_DATADIR_NAME{"Newcoin"};
#else
static const std::string NEWCOIN_DATADIR_NAME{".newcoin"};
#endif

BOOST_FIXTURE_TEST_SUITE(newcoin_params_tests, BasicTestingSetup)

BOOST_AUTO_TEST_CASE(mainnet_identity)
{
    const auto params{CreateChainParams(*m_node.args, ChainType::MAIN)};
    const MessageStartChars expected_magic{0xf3, 0xc4, 0xb9, 0xd1};
    BOOST_CHECK(params->MessageStart() == expected_magic);
    BOOST_CHECK_EQUAL(params->GetDefaultPort(), 9733);
    BOOST_CHECK_EQUAL(params->Bech32HRP(), "nwc");
    BOOST_CHECK(params->DNSSeeds().empty());
    BOOST_CHECK(params->FixedSeeds().empty());
    const auto& consensus{params->GetConsensus()};
    BOOST_CHECK_EQUAL(consensus.powLimit.GetHex(), "00000fffffffffffffffffffffffffffffffffffffffffffffffffffffffffff");
    BOOST_CHECK_EQUAL(params->GenesisBlock().nBits, 0x1e0fffffU);
    BOOST_CHECK_EQUAL(consensus.BIP34Height, 1);
    BOOST_CHECK_EQUAL(consensus.CSVHeight, 1);
    BOOST_CHECK_EQUAL(consensus.SegwitHeight, 0);
    BOOST_CHECK(consensus.nMinimumChainWork == uint256{});
    BOOST_CHECK(consensus.defaultAssumeValid == uint256{});
}

BOOST_AUTO_TEST_CASE(mainnet_genesis_message)
{
    const auto params{CreateChainParams(*m_node.args, ChainType::MAIN)};
    const CTransaction& coinbase{*params->GenesisBlock().vtx[0]};
    const std::string script_sig{coinbase.vin[0].scriptSig.begin(), coinbase.vin[0].scriptSig.end()};
    BOOST_CHECK(script_sig.find(" IF YOU CAN DREAM IT, YOU CAN DO IT") != std::string::npos);
    BOOST_CHECK(coinbase.vout[0].scriptPubKey == CScript() << OP_RETURN);
    BOOST_CHECK_EQUAL(coinbase.vout[0].nValue, CAmount{5'000'000});
}

BOOST_AUTO_TEST_CASE(mainnet_rpc_port)
{
    BOOST_CHECK_EQUAL(CreateBaseChainParams(ChainType::MAIN)->RPCPort(), 9732);
}

BOOST_AUTO_TEST_CASE(testnets_isolated)
{
    const auto test3{CreateChainParams(*m_node.args, ChainType::TESTNET)};
    const auto test4{CreateChainParams(*m_node.args, ChainType::TESTNET4)};
    BOOST_CHECK(test3->DNSSeeds().empty() && test3->FixedSeeds().empty());
    BOOST_CHECK(test4->DNSSeeds().empty() && test4->FixedSeeds().empty());
    BOOST_CHECK(test3->MessageStart() == (MessageStartChars{0xf3, 0xc4, 0xb9, 0x0b}));
    BOOST_CHECK(test4->MessageStart() == (MessageStartChars{0xf3, 0xc4, 0xb9, 0x1c}));
}

BOOST_AUTO_TEST_CASE(mainnet_addresses)
{
    // BasicTestingSetup selects MAIN.
    const CPubKey pubkey{GenerateRandomKey().GetPubKey()};
    BOOST_CHECK_EQUAL(EncodeDestination(PKHash(pubkey)).front(), 'N');
    BOOST_CHECK_EQUAL(EncodeDestination(ScriptHash(GetScriptForDestination(PKHash(pubkey)))).front(), 'Q');
    BOOST_CHECK(EncodeDestination(WitnessV0KeyHash(pubkey)).starts_with("nwc1"));
    // Bitcoin mainnet addresses must be rejected.
    BOOST_CHECK(!IsValidDestination(DecodeDestination("bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq")));
    BOOST_CHECK(!IsValidDestination(DecodeDestination("1BvBMSEYstWetqTFn5Au4m4GFg7xJaNVN2")));
    BOOST_CHECK(!IsValidDestination(DecodeDestination("3J98t1WpEZ73CNmQviecrnyiWrnqRhWNLy")));
}

BOOST_AUTO_TEST_CASE(branding)
{
    BOOST_CHECK_EQUAL(std::string{BITCOIN_CONF_FILENAME}, "newcoin.conf");
    BOOST_CHECK_EQUAL(fs::PathToString(GetDefaultDataDir().filename()), NEWCOIN_DATADIR_NAME);
    BOOST_CHECK_EQUAL(UA_NAME, "Newcoin");
    BOOST_CHECK_EQUAL(CLIENT_VERSION, 1'00'00);
}

BOOST_AUTO_TEST_SUITE_END()
