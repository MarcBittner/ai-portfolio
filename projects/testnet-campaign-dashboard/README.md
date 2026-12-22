# testnet-campaign-dashboard

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://testnet-campaign-dashboard-demo.tanglement.dev

![onboarding steps beside the campaign funnel and leaderboard](docs/screenshot.png)

A team running an incentivized testnet for tokenized real-world assets has to get people from "I have a wallet" to staking, lending and borrowing, then pay out points it can defend. This demo does both: a guided onboarding on one side, a campaign dashboard on the other, and points counted only from what the blockchain actually recorded. All wallets, assets and money are invented.

## Try it

The page sleeps when idle, so the first load can take a minute.

1. Press **Create test wallet and sign in**. You see your address and no points. No wallet extension is needed and no transaction is sent.
2. Press **Claim $10,000 test funds**, then **Swap $4,000 into tTBILL**, then **Lend 3,000 tTBILL**. Each one is a real transaction on a local test chain. Your points and rank move, and the drop-off chart counts you.
3. Press **Borrow $1,000**, then **Loop x2**. Press **Borrow $1,000** again: the contract refuses, because it would pass 70% loan-to-value.
4. Press **Reorg the last block**. The chain replaces its newest block, so your loop disappears and the loop bonus is taken back.
5. Press **Stall the indexer**. An **IndexerLag** alert turns the status bar red. Press **Resume indexer** and it catches up and resolves.

## Why it is built this way

- Points are calculated from indexed contract events, never stored as totals. When the chain reorganizes, deleting the dropped events is enough to correct every score and the funnel.
- The indexer remembers each block's hash and compares it before reading on. That is how it notices a reorg even when the block number has not moved.
- The browser reaches the chain only through a filter that allows reads and signed calls to the one campaign contract. Node admin methods, contract deploys and value transfers are refused.
- Sign-in is a signed one-time message. It costs no gas and the message cannot be replayed.

## Technical details

- React 19 and TypeScript, built with Vite. viem signs in the browser with a throwaway key kept in local storage.
- Node 22 and Express, PostgreSQL 15 with parameterised SQL.
- Solidity contract compiled with solc, running on Anvil inside the same container. Data resets on restart and visitors share it.
- `/metrics` exposes block height, indexer lag, reorgs, rolled back events and firing alerts in Prometheus format. `/health` checks the database and the chain.
- Tests run the contract and indexer against a real Anvil chain and PostgreSQL: no double counting, reorg rollback, lag alert, borrow limit, signature check and the RPC filter.
- Not included: a public testnet, browser wallet extensions, sybil resistance beyond per-action point caps, alert delivery to a pager.

```sh
docker build -t testnet-campaign-dashboard . && docker run -p 8080:8080 testnet-campaign-dashboard
```
