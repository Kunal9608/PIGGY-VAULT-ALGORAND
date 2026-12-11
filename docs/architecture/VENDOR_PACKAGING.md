# Vendor Browser SDK Packaging (No Runtime Vite/Node.js)

PIGGY VAULT V2.0 serves native ES modules directly from FastAPI without Vite, Webpack, or Node.js at runtime or deployment time.

## Locally Hosted Vendor Distributions

1. **Algorand JS SDK (`frontend/vendor/algorand/`)**
   - `algosdk.esm.js`: Browser-compatible ES module bundled from `algosdk@2.11.0` with `Buffer` polyfill (`buffer@6.0.3`).
   - `algosdk.min.js`: Pinned UMD fallback distribution.

2. **Pera Wallet Connect (`frontend/vendor/pera-wallet/`)**
   - `pera-wallet-connect.esm.js`: Browser-compatible ES module bundled from `@perawallet/connect@1.5.2` with `Buffer` polyfill and `process.env.NODE_ENV="production"` inlined.

## Reproducing the One-Time Vendor Packaging Step

If upgrading SDK versions in an offline/build sandbox, regenerate the static ES module distributions once and commit the resulting artifacts to `frontend/vendor/`:

```powershell
# Pera Wallet Connect ESM
@"
import { Buffer } from 'buffer';
if (typeof window !== 'undefined' && !window.Buffer) window.Buffer = Buffer;
if (typeof globalThis !== 'undefined' && !globalThis.Buffer) globalThis.Buffer = Buffer;
export { PeraWalletConnect, closePeraWalletSignTxnToast } from '@perawallet/connect';
"@ | esbuild --bundle --format=esm --platform=browser --minify --define:global=globalThis --define:process.env.NODE_ENV='"production"' --outfile=frontend/vendor/pera-wallet/pera-wallet-connect.esm.js

# Algorand SDK ESM
@"
import { Buffer } from 'buffer';
if (typeof window !== 'undefined' && !window.Buffer) window.Buffer = Buffer;
if (typeof globalThis !== 'undefined' && !globalThis.Buffer) globalThis.Buffer = Buffer;
import * as algosdk from 'algosdk';
export default algosdk;
export * from 'algosdk';
"@ | esbuild --bundle --format=esm --platform=browser --minify --define:global=globalThis --outfile=frontend/vendor/algorand/algosdk.esm.js
```

No `npm install`, Node.js, or Vite is required to run, test, or deploy PIGGY VAULT V2.0.
