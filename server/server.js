const express = require('express');
const cors = require('cors');
const path = require('path');
const axios = require('axios');
const db = require('./database');

const app = express();
const PORT = 3000;

app.use(cors());
app.use(express.json());
app.use(express.static(path.join(__dirname, '../client/dist')));

// Initialize Database
db.initDb();

// CoinGecko API: Fetch ALGO price in INR
app.get('/api/price', async (req, res) => {
    console.log("GET /api/price request received");
    try {
        const url = 'https://api.coingecko.com/api/v3/simple/price?ids=algorand&vs_currencies=inr';
        const response = await axios.get(url, {
            headers: { 'User-Agent': 'Mozilla/5.0' }
        });
        
        console.log("CoinGecko Response:", response.data);
        
        if (response.data && response.data.algorand) {
            res.json(response.data.algorand);
        } else {
            console.warn("Unexpected response format from CoinGecko");
            res.status(500).json({ error: "Invalid response from price API" });
        }
    } catch (error) {
        console.error("Error fetching price from CoinGecko:", error.message);
        res.status(500).json({ error: "Failed to fetch price" });
    }
});

// GET /api/goals/:wallet
app.get('/api/goals/:wallet', (req, res) => {
    db.getAllGoals(req.params.wallet, (err, rows) => {
        if (err) return res.status(500).json({ error: err.message });
        res.json(rows);
    });
});

// POST /api/create-goal
app.post('/api/create-goal', (req, res) => {
    db.createGoal(req.body, (err, id) => {
        if (err) return res.status(500).json({ error: err.message });
        res.json({ success: true, id });
    });
});

// POST /api/update-deposit
app.post('/api/update-deposit', (req, res) => {
    const { wallet, goal_name, amount } = req.body;
    db.updateDeposit(wallet, goal_name, amount, (err) => {
        if (err) return res.status(500).json({ error: err.message });
        res.json({ success: true });
    });
});

// POST /api/withdraw
app.post('/api/withdraw', (req, res) => {
    const { wallet, goal_name } = req.body;
    db.updateStatus(wallet, goal_name, 'completed', (err) => {
        if (err) return res.status(500).json({ error: err.message });
        res.json({ success: true });
    });
});

app.listen(PORT, () => {
    console.log(`Server running at http://localhost:${PORT}`);
});
