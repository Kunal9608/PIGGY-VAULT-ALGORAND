/**
 * Pera Wallet Connect & Algorand SDK Wrapper (Native ES Modules, Zero Vite).
 */
import algosdk from "/vendor/algorand/algosdk.esm.js";
import { PeraWalletConnect } from "/vendor/pera-wallet/pera-wallet-connect.esm.js";
import { store } from "../store/store.js";

const peraWallet = new PeraWalletConnect();

function getAlgodClient() {
  const algodUrl = store.state.publicConfig?.algorand_algod_url || "https://testnet-api.algonode.cloud";
  return new algosdk.Algodv2("", algodUrl, "");
}

export async function restoreWalletSession() {
  try {
    const accounts = await peraWallet.reconnectSession();
    if (accounts?.length) {
      store.setState({ peraConnectedAddress: accounts[0] });
      peraWallet.connector?.on("disconnect", () => {
        store.setState({ peraConnectedAddress: null });
      });
      return accounts[0];
    }
  } catch {
    // Expected when no prior WalletConnect session exists
  }
  return null;
}

export async function connectPeraWallet() {
  await peraWallet.disconnect().catch(() => {});
  const accounts = await peraWallet.connect();
  if (!accounts?.length) {
    throw new Error("No wallet account returned by Pera Wallet.");
  }
  store.setState({ peraConnectedAddress: accounts[0] });
  peraWallet.connector?.on("disconnect", () => {
    store.setState({ peraConnectedAddress: null });
  });
  return accounts[0];
}

export async function disconnectPeraWallet() {
  await peraWallet.disconnect().catch(() => {});
  store.setState({ peraConnectedAddress: null });
}

export async function signOwnershipChallenge(walletAddress, message) {
  const bytes = new TextEncoder().encode(message);
  const signed = await peraWallet.signData([{ data: bytes, message: "PIGGY VAULT Ownership Verification" }], walletAddress);
  const sigBytes = signed[0];
  let binary = "";
  for (let i = 0; i < sigBytes.length; i++) {
    binary += String.fromCharCode(sigBytes[i]);
  }
  return btoa(binary);
}

export async function signAndSendIntentTxns(unsignedTxnsB64, signerAddress) {
  const decodedTxns = unsignedTxnsB64.map((b64) => {
    const bin = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
    return algosdk.decodeUnsignedTransaction(bin);
  });

  const group = decodedTxns.map((txn) => ({ txn, signers: [signerAddress] }));
  const signedTxns = await peraWallet.signTransaction([group]);
  const client = getAlgodClient();
  const res = await client.sendRawTransaction(signedTxns).do();
  return res.txId || res.txid;
}
