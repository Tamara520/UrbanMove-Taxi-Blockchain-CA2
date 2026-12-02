# UrbanMove Taxi Services – Blockchain Booking & Payment DApp (CA2)

**Module:** Distributed Digital Transactions – BSc (Hons) Computing in IT, Year 3
**College:** CCT College Dublin
**Lecturer:** Dr. Muhammad Iqbal
**Student:** Tsolmon Jargalsaikhan – 2024520
**Assessment:** CA2 (40%)

---

## 1. Overview

UrbanMove Taxi Services, an Irish taxi company, wants to use blockchain to improve
transparency, security and efficiency in passenger bookings, journey records,
driver verification and fare payments.

This repository contains a prototype **Solidity smart contract** that automates a
taxi booking and fare payment between a passenger and a driver. The fare is held in
**escrow** by the contract and released automatically when the journey is completed.

## 2. Key features

| Feature | Function(s) |
|---|---|
| Driver onboarding and verification | `registerDriver`, `verifyDriver`, `suspendDriver` |
| Taxi booking with fare escrow | `requestRide` (payable) |
| Journey lifecycle | `acceptRide`, `startRide`, `completeRide` |
| Automatic payment release (90% driver / 10% UrbanMove) | `confirmAndPay` |
| Self-enforcing payment if passenger does not respond | `claimPayment` (after 2-minute window) |
| Cancellation and refunds (10% late-cancellation fee) | `cancelRide` |
| Dispute handling | `raiseDispute`, `resolveDispute` |
| Driver rating (1–5 stars) | `rateDriver`, `getDriverRating` |
| Emergency stop | `setPaused` |
| Privacy by design (hashes only on-chain) | `hashData` |

### Ride state machine

```
Requested ──► Accepted ──► InProgress ──► Completed ──► Paid
    │             │                           │
    └──► Cancelled ◄┘                         └──► Disputed ──► Resolved
```

## 3. Smart contract design principles

| Principle | How it is applied in `UrbanMoveTaxi.sol` |
|---|---|
| **Observability** | Every state change emits an event (`RideRequested`, `PaymentReleased`, …); public getters allow passengers, drivers and UrbanMove to inspect each ride. |
| **Verifiability** | A strict state machine with `require` checks proves each step happened in the correct order. |
| **Privity** | Role modifiers (`onlyAdmin`, `onlyRidePassenger`, `onlyRideDriver`) restrict who can act on a ride. |
| **Enforceability** | The fare is locked in escrow and released by code; the driver can claim payment automatically if the passenger does not confirm. |

## 4. Privacy and GDPR

No personal data is stored on-chain. Driver licence references and pickup/drop-off
locations are stored only as **keccak256 hashes** (`bytes32`). Personal data remains
off-chain, which supports GDPR data minimisation and the right to erasure
(GDPR Art. 5 and 17; Irish Data Protection Act 2018).

## 5. Technology stack

- **Solidity** 0.8.20 (optimizer 200 runs, EVM `shanghai`)
- **Remix IDE**: compile and deploy
- **MetaMask**: wallet and transaction signing
- **Ganache** v7.9: local Ethereum blockchain (chain ID 1337)
- **Python** 3 with **web3.py** 6.20: automated deployment and testing
- **Shell script**: one-command demo runner

## 6. Repository structure

```
UrbanMove-Taxi-Blockchain-CA2/
├── contracts/
│   └── UrbanMoveTaxi.sol        # Smart contract
├── scripts/
│   ├── deploy_and_demo.py       # Python: deploys and runs every scenario
│   └── run_demo.sh              # Shell runner
├── build/
│   └── UrbanMoveTaxi.json       # Compiled ABI and bytecode (solc 0.8.20)
├── docs/
│   └── demo_output.txt          # Full output of the latest demo run
├── screenshots/                 # Execution evidence (Remix, MetaMask, Ganache, Python)
├── diagram/                     # Q3 diagram
├── poster/                      # Poster presentation
├── requirements.txt
└── README.md
```

## 7. How to run

### 7.1 Start Ganache (keep this window open)

```bash
ganache -p 7545 --chain.chainId 1337 -a 10 -e 100 -d
```

### 7.2 Option A: automated demo (Python + Shell)

```bash
git clone https://github.com/Tamara520/UrbanMove-Taxi-Blockchain-CA2.git
cd UrbanMove-Taxi-Blockchain-CA2
chmod +x scripts/run_demo.sh
./scripts/run_demo.sh
```

The script creates a virtual environment, installs dependencies, deploys the
contract and runs all scenarios. Output is saved to `docs/demo_output.txt`.
If the Solidity compiler cannot be downloaded, the script uses the compiled
artefact in `build/UrbanMoveTaxi.json`.

### 7.3 Option B: manual (Remix + MetaMask)

1. Add the network to MetaMask: RPC `http://127.0.0.1:7545`, chain ID `1337`, symbol `ETH`.
2. Import Ganache accounts 0, 1 and 2 as **Admin**, **Driver** and **Passenger**.
3. Open `contracts/UrbanMoveTaxi.sol` in [Remix](https://remix.ethereum.org).
4. Compile with **0.8.20**, EVM **shanghai**, optimizer **200**.
5. Deploy with environment **Browser Extension → MetaMask** using the Admin account.

## 8. Test results

The Python demo covers successful flows and expected failures:

| # | Scenario | Result |
|---|---|---|
| 1 | Driver registration and verification | ✅ |
| 2 | Booking, escrow and payment release (0.9 ETH driver / 0.1 ETH platform) | ✅ |
| 3 | Passenger rating | ✅ |
| 4 | Cancellations and refunds | ✅ |
| 5 | Dispute raised and resolved (50/50) | ✅ |
| 6 | Automatic driver claim after confirmation window | ✅ |
| 7 | Driver suspension and emergency pause | ✅ |
| 8 | Final state: no funds left in escrow | ✅ |

**Result: 29 checks passed, 0 failed.**

Access-control and state-machine reverts tested include: `Only UrbanMove admin`,
`Only verified drivers`, `Fare must be greater than zero`, `Ride not in progress`,
`Only the ride passenger`, `Stars must be 1-5`, `Ride already rated`,
`Confirmation window still open`, `Percent must be 0-100`, `Bookings are paused`
and `Use requestRide to pay a fare`.

## 9. Screenshots

| File | Description |
|---|---|
| `01_repo.png` | GitHub repository |
| `02_ganache.png` | Ganache local blockchain and accounts |
| `03_metamask.png` | MetaMask connected to Remix on Ganache Local |
| `04_compile.png` | Compilation with solc 0.8.20 |
| `05_deploy_metamask.png` | MetaMask deployment confirmation |
| `06_deployed.png` | Deployment transaction confirmed |
| `07a_hashdata.png` | Licence hash: privacy by design |
| `25`–`29_python_part*.png` | Python demo output, sections 1–8 and final result |

## 10. Limitations

This is a prototype on a local test network. A production system would need a
permissioned or Layer-2 network for lower fees and higher throughput, a trusted
oracle for GPS/journey data, stablecoin or fiat payment integration, and a
professional security audit.

## 11. Author

Tsolmon Jargalsaikhan – 2024520 – CCT College Dublin
