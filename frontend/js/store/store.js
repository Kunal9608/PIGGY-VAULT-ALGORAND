/**
 * Centralized Reactive Application State Store.
 */
const listeners = new Set();

export const store = {
  state: {
    initialized: false,
    user: null,
    csrfToken: null,
    publicConfig: null,
    priceQuote: null,
    wallets: [],
    vaults: [],
    transactions: [],
    notifications: [],
    unreadCount: 0,
    peraConnectedAddress: null,
    sseStatus: "disconnected",
    lastEventId: 0,
  },

  setState(patch) {
    Object.assign(this.state, patch);
    for (const fn of listeners) {
      try {
        fn(this.state);
      } catch (err) {
        console.error("Store listener error", err);
      }
    }
  },

  subscribe(fn) {
    listeners.add(fn);
    return () => listeners.delete(fn);
  },

  clearSession() {
    this.setState({
      user: null,
      csrfToken: null,
      wallets: [],
      vaults: [],
      transactions: [],
      notifications: [],
      unreadCount: 0,
      sseStatus: "disconnected",
    });
  },
};
