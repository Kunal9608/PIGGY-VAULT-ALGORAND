import { Buffer } from 'buffer';
window.Buffer = Buffer;
import { PeraWalletConnect } from '@perawallet/connect';
import algosdk from 'algosdk';

window.onerror = function (msg, url, line, col, error) {
    console.error("JS ERROR:", msg, "at line:", line);
};

console.log("APP STARTED 🚀");
console.log("algosdk:", typeof algosdk);
console.log("pera:", typeof PeraWalletConnect);

// CONFIG
const APP_ID = 757858796; // MUST BE UPDATED AFTER DEPLOYMENT
const ALGOD_SERVER = "https://testnet-api.algonode.cloud";
const BACKEND_URL = "http://127.0.0.1:3000";

// ALGO SDK Initialization (from CDN)
const client = new algosdk.Algodv2("", ALGOD_SERVER, "");

// Pera Wallet Initialization (Global Object)
const peraWallet = new PeraWalletConnect();

// STATE
let account = null;
let algoPriceInr = 0;
let goals = [];

// DOM ELEMENTS
const connectBtn = document.getElementById('connect-btn');
const disconnectBtn = document.getElementById('disconnect-btn');
const walletStatus = document.getElementById('wallet-status');
const walletActions = document.getElementById('wallet-actions');
const addrDisplay = document.getElementById('addr-display');
const algoPriceDisplay = document.getElementById('algo-price');
const goalForm = document.getElementById('goal-form');
const goalsContainer = document.getElementById('goals-container');
const targetInrInput = document.getElementById('target-inr');
const algoHint = document.getElementById('algo-hint');

// INIT
async function init() {
    try {
        console.log("INIT START");

        await fetchPrice();

        console.log("INIT DONE");

    } catch (e) {
        console.error("INIT ERROR:", e);
    }

    // Reconnect session on page load
    peraWallet.reconnectSession().then((accounts) => {
        if (accounts.length) {
            console.log("Reconnected to Pera Wallet");
            setupAccount(accounts[0]);
        }
    }).catch(e => {
        console.warn("Reconnect session failed - typical if no previous session exists:", e);
    });

    // Add Lifecycle Event Listeners
    peraWallet.on("connect", (accounts) => {
        console.log("Wallet connected (event listener):", accounts);
    });

    peraWallet.on("disconnect", () => {
        console.log("Wallet disconnected (event listener)");
        account = null;
        updateUI();
    });
}

async function fetchPrice() {
    try {
        console.log("Fetching price...");

        const res = await fetch("http://127.0.0.1:3000/api/price");

        const data = await res.json();

        console.log("DATA:", data);
        algoPriceInr = data.inr;

        const el = document.getElementById("algo-price");

        if (el) {
            el.innerText = data.inr.toFixed(2);
        } else {
            console.error("Element not found");
        }

    } catch (e) {
        console.error("FETCH ERROR:", e);
    }
}

async function connectWallet() {
    console.log("Connecting wallet...");
    console.log("peraWallet instance:", peraWallet);

    try {
        // Reset session (important hard fix)
        await peraWallet.disconnect().catch(() => { });

        const newAccounts = await peraWallet.connect({
            shouldShowSignTxnToast: true
        });

        console.log("Connected accounts:", newAccounts);

        if (newAccounts.length > 0) {
            setupAccount(newAccounts[0]);
        }
    } catch (error) {
        console.error("Wallet connect error:", error);
        alert("Wallet connection failed. Make sure Pera Wallet is installed and updated.");
    }
}

async function disconnectWallet() {
    try {
        await peraWallet.disconnect();
        account = null;
        updateUI();
    } catch (error) {
        console.error("Disconnect error:", error);
    }
}

function setupAccount(addr) {
    account = addr;
    addrDisplay.innerText = addr.substring(0, 8) + "...";
    updateUI();
    fetchGoals();
}

function updateUI() {
    if (account) {
        walletStatus.classList.add('hidden');
        connectBtn.classList.add('hidden');
        walletActions.classList.remove('hidden');
    } else {
        walletStatus.classList.remove('hidden');
        connectBtn.classList.remove('hidden');
        walletActions.classList.add('hidden');
        goalsContainer.innerHTML = '<p class="empty-msg">Connect wallet to see your goals.</p>';
    }
}

async function fetchGoals() {
    if (!account) return;
    try {
        const res = await fetch(`${BACKEND_URL}/api/goals/${account}`);
        goals = await res.json();
        renderGoals();
    } catch (e) { console.error("Goals fetch failed"); }
}

function renderGoals() {
    if (goals.length === 0) {
        goalsContainer.innerHTML = '<p class="empty-msg">No goals yet. Create one!</p>';
        return;
    }
    goalsContainer.innerHTML = '';
    goals.forEach(g => {
        const progress = (g.deposited_algo / g.target_algo) * 100;
        const currentInr = (g.deposited_algo * algoPriceInr).toFixed(0);

        const currentUnix = Math.floor(Date.now() / 1000);
        const isGoalMet = g.deposited_algo >= g.target_algo;
        const isExpired = currentUnix >= g.deadline;

        let displayStatus = g.status;
        if (g.status === 'active') {
            if (isGoalMet) displayStatus = 'completed';
            else if (isExpired) displayStatus = 'expired';
        }

        const canWithdraw = g.status !== 'completed' && (isGoalMet || isExpired);
        const canDeposit = g.status === 'active' && !isGoalMet && !isExpired;

        const card = document.createElement('div');
        card.className = 'goal-item';
        card.innerHTML = `
            <div class="goal-header">
                <span class="goal-title">${g.goal_name}</span>
                <span class="status-badge ${displayStatus}-badge">${displayStatus}</span>
            </div>
            <div class="progress-info">
                <span>₹${currentInr} / ₹${g.target_inr}</span>
                <span>${progress.toFixed(1)}%</span>
            </div>
            <div class="progress-bg">
                <div class="progress-fill" style="width: ${Math.min(progress, 100)}%"></div>
            </div>
            <div class="hint">${g.deposited_algo.toFixed(2)} / ${g.target_algo.toFixed(2)} ALGO</div>
            <div class="goal-footer">
                <button class="btn-primary" onclick="deposit('${g.goal_name}')" ${!canDeposit ? 'disabled' : ''}>Deposit</button>
                <button class="btn-danger" onclick="withdraw('${g.goal_name}')" ${!canWithdraw ? 'disabled' : ''}>Withdraw</button>
            </div>
        `;
        goalsContainer.appendChild(card);
    });
}

// LOGIC
targetInrInput.addEventListener('input', (e) => {
    const val = e.target.value;
    if (val && algoPriceInr) {
        algoHint.innerText = (val / algoPriceInr).toFixed(2);
    }
});

goalForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (!account) return alert("Connect wallet first!");
    if (APP_ID === 0) return alert("Set APP_ID in app.js!");

    const name = document.getElementById('goal-title').value;
    const inr = parseFloat(document.getElementById('target-inr').value);
    const date = document.getElementById('goal-deadline').value;
    const algo = inr / algoPriceInr;
    const deadline = Math.floor(new Date(date).getTime() / 1000);

    try {
        showToast("Requesting Blockchain Transaction...");
        const params = await client.getTransactionParams().do();
        const goalBytes = new TextEncoder().encode(name);

        const txn = algosdk.makeApplicationNoOpTxnFromObject({
            from: account,
            suggestedParams: params,
            appIndex: APP_ID,
            appArgs: [
                new TextEncoder().encode("create_goal"),
                goalBytes,
                algosdk.encodeUint64(Math.floor(algo * 1000000)),
                algosdk.encodeUint64(deadline)
            ],
            boxes: [{ appIndex: APP_ID, name: concatBytes(algosdk.decodeAddress(account).publicKey, goalBytes) }]
        });

        const signed = await peraWallet.signTransaction([[{ txn, signers: [account] }]]);
        await client.sendRawTransaction(signed).do();

        // Update Backend
        await fetch(`${BACKEND_URL}/api/create-goal`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                wallet_address: account,
                goal_name: name,
                target_inr: inr,
                target_algo: algo,
                deadline: deadline
            })
        });

        alert("Goal Created on Blockchain & Database!");
        fetchGoals();
    } catch (err) {
        console.error(err);
        alert("Action Failed: " + err.message);
    }
});

async function deposit(goalName) {
    const amt = prompt("Amount in ALGO to deposit:");
    if (!amt || isNaN(amt)) return;

    try {
        const params = await client.getTransactionParams().do();
        const goalBytes = new TextEncoder().encode(goalName);
        const microAmt = Math.floor(parseFloat(amt) * 1000000);

        const payTxn = algosdk.makePaymentTxnWithSuggestedParamsFromObject({
            from: account,
            to: algosdk.getApplicationAddress(APP_ID),
            amount: microAmt,
            suggestedParams: params
        });

        const callTxn = algosdk.makeApplicationNoOpTxnFromObject({
            from: account,
            suggestedParams: params,
            appIndex: APP_ID,
            appArgs: [new TextEncoder().encode("deposit"), goalBytes],
            boxes: [{ appIndex: APP_ID, name: concatBytes(algosdk.decodeAddress(account).publicKey, goalBytes) }]
        });

        algosdk.assignGroupID([payTxn, callTxn]);
        const signed = await peraWallet.signTransaction([
            [{ txn: payTxn, signers: [account] }, { txn: callTxn, signers: [account] }]
        ]);
        await client.sendRawTransaction(signed).do();

        // Update Backend
        await fetch(`${BACKEND_URL}/api/update-deposit`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ wallet: account, goal_name: goalName, amount: parseFloat(amt) })
        });

        alert("Deposit Confirmed!");
        fetchGoals();
    } catch (e) { alert("Deposit failed"); }
}

async function withdraw(goalName) {
    try {
        const params = await client.getTransactionParams().do();
        const goalBytes = new TextEncoder().encode(goalName);

        const txn = algosdk.makeApplicationNoOpTxnFromObject({
            from: account,
            suggestedParams: params,
            appIndex: APP_ID,
            appArgs: [new TextEncoder().encode("withdraw"), goalBytes],
            boxes: [{ appIndex: APP_ID, name: concatBytes(algosdk.decodeAddress(account).publicKey, goalBytes) }]
        });

        const signed = await peraWallet.signTransaction([[{ txn, signers: [account] }]]);
        await client.sendRawTransaction(signed).do();

        // Update Backend
        await fetch(`${BACKEND_URL}/api/withdraw`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ wallet: account, goal_name: goalName })
        });

        alert("Funds Withdrawn Successfully!");
        fetchGoals();
    } catch (e) { alert("Withdraw failed. Conditions not met?"); }
}

// UTILS
function concatBytes(a, b) {
    const c = new Uint8Array(a.length + b.length);
    c.set(a); c.set(b, a.length);
    return c;
}

function showToast(msg) {
    const t = document.getElementById('toast');
    if (t) {
        t.innerText = msg;
        t.classList.remove('hidden');
        setTimeout(() => t.classList.add('hidden'), 3000);
    }
}

// EXPOSE TO WINDOW FOR HTML ONCLICK
window.deposit = deposit;
window.withdraw = withdraw;

// EVENT LISTENERS
connectBtn.addEventListener("click", () => {
    console.log("CLICK DETECTED");
    connectWallet();
});
disconnectBtn.addEventListener('click', disconnectWallet);

// Start Initialization
init();
