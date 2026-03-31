# 💰 PIGGY@BIT: Decentralized Savings Vault

![PIGGY@BIT Banner](piggy_bit_banner_1774960432314.png)

## 🚀 Overview

**PIGGY@BIT** is a next-generation, decentralized savings platform built on the **Algorand Blockchain**. It empowers users to reach their financial milestones by locking funds into secure, condition-based smart contracts. Whether you're saving for a new gadget, a trip, or a long-term investment, PIGGY@BIT ensures your discipline through on-chain enforcement.

> [!IMPORTANT]
> Funds locked in a PIGGY@BIT goal can only be withdrawn once the **Target Amount** is reached or the **Deadline** has passed. This "forced discipline" is the core of the decentralized piggy bank!

---

## ✨ Key Features

- **🎯 Goal-Oriented Savings**: Create custom goals with specific INR/ALGO targets and deadlines.
- **🛡️ Smart Contract Security**: Your ALGO is held in a secure vault controlled by a PyTeal smart contract. No central authority can access your funds.
- **📦 Box Storage Architecture**: Utilizes Algorand's advanced "Box Storage" to support infinite unique goals per user without global state bloat.
- **💹 Real-time Price Tracking**: Integrated with **CoinGecko API** for live ALGO/INR price conversions, making it easy to save in your local currency.
- **🔌 Pera Wallet Integration**: Seamless, secure authentication and transaction signing using the industry-standard Pera Wallet.
- **📊 Progress Analytics**: Visual progress bars and status badges (Active, Completed, Expired) to track your journey.

---

## 🛠️ Tech Stack

### Frontend
- **Framework**: [Vite](https://vitejs.dev/) + Vanilla JavaScript
- **Styling**: Modern CSS3 with Glassmorphism aesthetics
- **Wallet**: [@perawallet/connect](https://perawallet.app/)
- **SDK**: [algosdk](https://github.com/algorand/js-algorand-sdk)

### Backend
- **Server**: Node.js + Express
- **Database**: SQLite3 (Local goal tracking and metadata)
- **APIs**: CoinGecko API (Price fetching)

### Blockchain (Smart Contracts)
- **Language**: PyTeal (Python-based TEAL)
- **Storage**: Box Storage (Per-goal data)
- **Network**: Algorand Testnet

---

## 🏗️ System Architecture

```mermaid
graph LR
    A[User / Frontend] -- Sign Txns --> B(Pera Wallet)
    A -- REST API --> C[Node.js Server]
    C -- Fetch Price --> D[CoinGecko API]
    C -- Store Metadata --> E[(SQLite DB)]
    B -- Broadcast --> F[Algorand Network]
    F -- Storage --> G{{Smart Contract / Box Storage}}
```

---

## 📖 Getting Started

### Prerequisites
- Node.js (v16+)
- Python (v3.10+) for contract compilation
- Pera Wallet installed on mobile

### 1. Contract Deployment
Navigate to the `contract` folder:
```bash
python contract.py   # Generates approval.teal and clear.teal
python deploy.py     # Deploys the contract and returns APP_ID
```

### 2. Backend Setup
Navigate to the `server` folder:
```bash
npm install
node server.js
```

### 3. Frontend Setup
Navigate to the `client` folder:
```bash
# Update APP_ID in app.js with the one from step 1
npm install
npm run dev
```

---

## 📜 Smart Contract Logic

The core logic is implemented in `approval_program()` with three main methods:

1. **`create_goal`**: Initializes a new Box storage for the user's specific goal, storing the target amount and deadline.
2. **`deposit`**: Accepts an ALGO payment and updates the `deposited` count within the corresponding Box.
3. **`withdraw`**: 
   - **Condition A**: Current Deposited >= Target Amount
   - **Condition B**: Current Time >= Deadline
   - If either is met, the contract sends the ALGO back to the sender and deletes the Box.

---

## 🎨 UI Preview

| Home Screen | Create Goal | Progress Tracker |
| :---: | :---: | :---: |
| _Sleek Hero Section_ | _Interactive Form_ | _Dynamic Progress Cards_ |

---

## ⚖️ License

Distributed under the MIT License. See `LICENSE` for more information.

---

<p align="center">
  Built with ❤️ for the Algorand Ecosystem.
</p>
