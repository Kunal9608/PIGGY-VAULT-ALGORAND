const sqlite3 = require('sqlite3').verbose();
const path = require('path');

const dbPath = path.resolve(__dirname, 'piggybank.db');
const db = new sqlite3.Database(dbPath);

function initDb() {
    db.serialize(() => {
        db.run(`
            CREATE TABLE IF NOT EXISTS goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                wallet_address TEXT NOT NULL,
                goal_name TEXT NOT NULL,
                target_inr REAL NOT NULL,
                target_algo REAL NOT NULL,
                deadline INTEGER NOT NULL,
                deposited_algo REAL DEFAULT 0,
                status TEXT DEFAULT 'active'
            )
        `);
    });
}

function getAllGoals(wallet, callback) {
    db.all("SELECT * FROM goals WHERE wallet_address = ?", [wallet], callback);
}

function createGoal(goal, callback) {
    const { wallet_address, goal_name, target_inr, target_algo, deadline } = goal;
    db.run(
        "INSERT INTO goals (wallet_address, goal_name, target_inr, target_algo, deadline) VALUES (?, ?, ?, ?, ?)",
        [wallet_address, goal_name, target_inr, target_algo, deadline],
        function(err) {
            callback(err, this.lastID);
        }
    );
}

function updateDeposit(wallet, goal_name, amount_algo, callback) {
    db.run(
        "UPDATE goals SET deposited_algo = deposited_algo + ? WHERE wallet_address = ? AND goal_name = ?",
        [amount_algo, wallet, goal_name],
        callback
    );
}

function updateStatus(wallet, goal_name, status, callback) {
    db.run(
        "UPDATE goals SET status = ? WHERE wallet_address = ? AND goal_name = ?",
        [status, wallet, goal_name],
        callback
    );
}

module.exports = {
    initDb,
    getAllGoals,
    createGoal,
    updateDeposit,
    updateStatus
};
