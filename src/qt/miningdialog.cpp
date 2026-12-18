// Copyright (c) 2026 The Newcoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#include <qt/miningdialog.h>

#include <common/system.h>
#include <interfaces/node.h>
#include <interfaces/wallet.h>
#include <key_io.h>
#include <outputtype.h>
#include <qt/walletmodel.h>
#include <univalue.h>
#include <util/translation.h>

#include <QFormLayout>
#include <QLabel>
#include <QMessageBox>
#include <QPushButton>
#include <QSpinBox>
#include <QTimer>
#include <QVBoxLayout>

#include <algorithm>

MiningDialog::MiningDialog(interfaces::Node& node, std::function<WalletModel*()> current_wallet, QWidget* parent)
    : QDialog(parent), m_node(node), m_current_wallet(std::move(current_wallet))
{
    setWindowTitle(tr("Mining"));
    m_threads = new QSpinBox(this);
    m_threads->setRange(1, std::max(1, GetNumCores()));
    m_toggle = new QPushButton(tr("Start mining"), this);
    m_status = new QLabel(tr("Not mining"), this);

    auto* form = new QFormLayout;
    form->addRow(tr("CPU threads:"), m_threads);
    form->addRow(tr("Status:"), m_status);
    auto* layout = new QVBoxLayout(this);
    layout->addLayout(form);
    layout->addWidget(m_toggle);

    connect(m_toggle, &QPushButton::clicked, this, &MiningDialog::toggleMining);
    auto* timer = new QTimer(this);
    connect(timer, &QTimer::timeout, this, &MiningDialog::refreshStatus);
    timer->start(2000);
    refreshStatus();
}

void MiningDialog::toggleMining()
{
    try {
        UniValue params(UniValue::VARR);
        if (m_node.executeRpc("getgenerate", UniValue(UniValue::VARR), "")["generate"].get_bool()) {
            params.push_back(false);
        } else {
            WalletModel* wallet{m_current_wallet()};
            if (!wallet) {
                QMessageBox::warning(this, tr("Mining"), tr("Open or create a wallet first. Mined coins are paid to a new address in it."));
                return;
            }
            const auto dest{wallet->wallet().getNewDestination(OutputType::BECH32, "mining")};
            if (!dest) {
                QMessageBox::warning(this, tr("Mining"), QString::fromStdString(util::ErrorString(dest).translated));
                return;
            }
            params.push_back(true);
            params.push_back(m_threads->value());
            params.push_back(EncodeDestination(*dest));
        }
        m_node.executeRpc("setgenerate", params, "");
    } catch (const UniValue& error) {
        QMessageBox::warning(this, tr("Mining"), QString::fromStdString(error.find_value("message").get_str()));
    } catch (const std::exception& e) {
        QMessageBox::warning(this, tr("Mining"), QString::fromStdString(e.what()));
    }
    refreshStatus();
}

void MiningDialog::refreshStatus()
{
    try {
        const UniValue info{m_node.executeRpc("getgenerate", UniValue(UniValue::VARR), "")};
        const bool running{info["generate"].get_bool()};
        m_toggle->setText(running ? tr("Stop mining") : tr("Start mining"));
        m_threads->setEnabled(!running);
        m_status->setText(running
            ? tr("Mining: %1 hashes/s, %2 blocks found").arg(info["hashespersec"].get_real(), 0, 'f', 0).arg(info["blocks_found"].getInt<int>())
            : tr("Not mining"));
    } catch (...) {
        m_status->setText(tr("Node not ready"));
    }
}
