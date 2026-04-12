# 💰 PIGGY VALUT: The Decentralized Savings Vault

<div align="center">
  <h3>Secure. Disciplined. On-Chain.</h3>
  <p>The next-generation, decentralized piggy bank that enforces your financial goals using Algorand’s advanced smart contracts.</p>
  
  [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
  [![Algorand](https://img.shields.io/badge/Blockchain-Algorand-blue?logo=algorand)](https://www.algorand.com/)
  [![Node.js](https://img.shields.io/badge/Backend-Node.js-green?logo=nodedotjs)](https://nodejs.org/)
  [![Vite](https://img.shields.io/badge/Frontend-Vite-646CFF?logo=vite)](https://vitejs.dev/)
</div>

---

## 🚀 Why PIGGY VAULT?

Traditional savings accounts are too easy to dip into. **PIGGY@BIT** solves this by locking your funds behind **condition-based smart contracts**. Whether you're saving for a vacation, a new gadget, or a long-term investment, our "forced discipline" ensures you stay on track.

> [!IMPORTANT]
> **On-Chain Enforcement**: Funds can only be withdrawn once your **Target Amount** is reached OR your **Deadline** has passed. No central authority (not even us!) can unlock your funds early.

---

## ✨ Premium Features

- **🎯 Precision Goal Setting**: Define goals in **INR/ALGO** with specific deadlines and target amounts.
- **🛡️ Trustless Security**: Your assets are held in individual vaults controlled by a **PyTeal** smart contract—your keys, your savings.
- **📦 Box Storage Architecture**: Leverages Algorand's state-of-the-art **Box Storage** to support unlimited, isolated goals per user with high efficiency.
- **💹 Real-time Price Intelligence**: Integrated with **CoinGecko API** for live ALGO/INR price conversions, making local currency saving seamless.
- **🔌 Native Wallet Integration**: Full support for **Pera Wallet Connect** for secure, industry-standard authentication and transaction signing.
- **📊 Interactive Analytics**: Sleek glassmorphic UI with dynamic progress bars and goal status tracking (Active, Completed, Expired).

---

## 🏗️ Technical Architecture

PIGGY@BIT uses a modern decentralised stack designed for speed, security, and scalability.

```mermaid
graph TD
    User["User Interface (Vite + Vanilla JS)"] -->|Pera Wallet SDK| Wallet["Pera Wallet / Connect"]
    User -->|API Requests| Server["Node.js Server (Express)"]
    Server -->|Fetch Price| CGAPI["CoinGecko API"]
    Server -->|Metadata Storage| DB[(SQLite Database)]
    Wallet -->|Broadcast Transactions| ALGO["Algorand Testnet"]
    ALGO -->|Enforced Logic| SC["Smart Contract (PyTeal)"]
    SC -->|Goal Isolation| BOXES["Box Storage (Per-Goal Vault)"]
```

---

## 📖 Getting Started

Follow these steps to set up the **PIGGY@BIT** ecosystem on your local machine.

### 📋 Prerequisites
- **Node.js**: v16 or higher
- **Python**: v3.10+ (for smart contract compilation)
- **Pera Wallet App**: Installed on your mobile device (testnet account ready)

### 1. Clone the Repository
```bash
git clone https://github.com/Kunal9608/PIGGY-VAULT-ALGORAND.git
cd PIGGY-VAULT-ALGORAND
```

### 2. Smart Contract Deployment
Navigate to the `contract` directory to compile and deploy the vault logic:
```bash
cd contract
pip install pyteal py-algorand-sdk # If not installed
python contract.py   # Generates approval.teal and clear.teal
python deploy.py     # Deploys to Testnet and returns your APP_ID
```
> [!TIP]
> Copy the generated `APP_ID`. You will need it for the frontend configuration.

### 3. Backend Implementation
The server handles price syncing and metadata tracking:
```bash
cd ../server
npm install
node server.js
```
*Server runs on `http://localhost:3000`*

### 4. Frontend Launch
Update the `client/app.js` with your new `APP_ID` before starting:
```bash
cd ../client
npm install
npm run dev
```
*Access the app at `http://localhost:5173`*

---

## 📜 Deep Dive: On-Chain Discipline

The core of PIGGY@BIT lies in the **PyTeal** `approval_program()`. We use three primary methods to ensure your savings are safe:

1.  **`create_goal`**: Initializes a unique storage Box using the goal name as the key. Stores `target_amount` and `deadline` on-chain.
2.  **`deposit`**: A secure atomic transaction that transfers ALGO to the application’s escrow address and updates the Box's balance.
3.  **`withdraw`**: Validates conditions before release:
    - **Pass 1**: `current_balance >= target_amount`
    - **Pass 2**: `current_time >= deadline_timestamp`
    - If valid, funds are sent back; otherwise, the transaction fails—enforcing your saving goal.

---

## 🗺️ Product Roadmap

- [ ] **Stage 1**: Dynamic interest-bearing vaults (via Algofi or Folklore integration).
- [ ] **Stage 2**: Multi-user "Joint Savings" groups.
- [ ] **Stage 3**: PIGGY DAO — Governance for fee structures and featured goals.
- [ ] **Stage 4**: Cross-chain support for stablecoin saving (USDC/USDT).

---

## 🤝 Contributing & Support

Contributions are what make the open source community such an amazing place to learn, inspire, and create. Any contributions you make are **greatly appreciated**.

*   Fork the Project
*   Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
*   Commit your Changes (`git commit -m 'Add some AmazingFeature'`)
*   Push to the Branch (`git push origin feature/AmazingFeature`)
*   Open a Pull Request

---

## ⚖️ License & Contact

Distributed under the MIT License. See `LICENSE` for more information.

**Project Link**: [https://github.com/Kunal9608/PIGGY-VAULT-ALGORAND](https://github.com/Kunal9608/PIGGY-VAULT-ALGORAND)

<p align="center">
  Built with 🚀 for the <b>Algorand Developer Ecosystem</b>.
</p>
