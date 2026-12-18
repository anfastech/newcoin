// Copyright (c) 2026 The Newcoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#ifndef BITCOIN_QT_MININGDIALOG_H
#define BITCOIN_QT_MININGDIALOG_H

#include <QDialog>

#include <functional>

class QLabel;
class QPushButton;
class QSpinBox;
class WalletModel;
namespace interfaces {
class Node;
} // namespace interfaces

/** Start/stop the built-in CPU miner and show its hash rate. */
class MiningDialog : public QDialog
{
    Q_OBJECT

public:
    MiningDialog(interfaces::Node& node, std::function<WalletModel*()> current_wallet, QWidget* parent = nullptr);

private Q_SLOTS:
    void toggleMining();
    void refreshStatus();

private:
    interfaces::Node& m_node;
    std::function<WalletModel*()> m_current_wallet;
    QSpinBox* m_threads;
    QPushButton* m_toggle;
    QLabel* m_status;
};

#endif // BITCOIN_QT_MININGDIALOG_H
