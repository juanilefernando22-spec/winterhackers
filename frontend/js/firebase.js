// WedWise AI — Modular Firebase Web SDK Client (v10.14.1)
// Loads public Firebase configuration dynamically from /api/firebase-config
// (backed by server-side .env environment variables; never hardcodes credentials).

const FB_VER = "10.14.1";
const APP_URL = `https://www.gstatic.com/firebasejs/${FB_VER}/firebase-app.js`;
const AUTH_URL = `https://www.gstatic.com/firebasejs/${FB_VER}/firebase-auth.js`;
const FS_URL = `https://www.gstatic.com/firebasejs/${FB_VER}/firebase-firestore.js`;

let _initPromise = null;
let _app = null;
let _auth = null;
let _db = null;
let _authMod = null;
let _fsMod = null;
let _meta = { configured: false, useEmulator: false, projectId: null, error: null, syncState: "offline" };
const _listeners = new Set();
const _syncSubscribers = new Set();

function _setSyncState(next) {
  if (_meta.syncState === next) return;
  _meta.syncState = next;
  for (const cb of _syncSubscribers) {
    try {
      cb(next);
    } catch {
      /* ignore subscriber errors */
    }
  }
}

export function onSyncStateChange(cb) {
  if (typeof cb === "function") _syncSubscribers.add(cb);
  return () => _syncSubscribers.delete(cb);
}

export function getFirebaseStatus() {
  return { ..._meta };
}

export function registerListener(unsub) {
  if (typeof unsub === "function") _listeners.add(unsub);
  return unsub;
}

export function clearListeners() {
  for (const unsub of _listeners) {
    try {
      unsub();
    } catch {
      /* ignore teardown errors */
    }
  }
  _listeners.clear();
  if (_meta.configured && _meta.syncState === "live") {
    _setSyncState("ready");
  }
}

export async function initFirebaseClient() {
  if (_initPromise) return _initPromise;
  _initPromise = (async () => {
    try {
      const res = await fetch("/api/firebase-config", { cache: "no-store" });
      if (!res.ok) throw new Error("Unable to load Firebase configuration from server.");
      const payload = await res.json();
      _meta = {
        configured: Boolean(payload.configured),
        useEmulator: Boolean(payload.useEmulator),
        projectId: payload.config?.projectId || null,
        error: null,
        syncState: payload.configured ? "ready" : "offline",
      };
      if (!payload.configured) {
        return { ready: false, ..._meta };
      }

      const [appMod, authMod, fsMod] = await Promise.all([
        import(APP_URL),
        import(AUTH_URL),
        import(FS_URL),
      ]);
      _authMod = authMod;
      _fsMod = fsMod;

      _app = appMod.getApps().length ? appMod.getApp() : appMod.initializeApp(payload.config);
      _auth = authMod.getAuth(_app);
      _db = fsMod.getFirestore(_app);

      await authMod.setPersistence(_auth, authMod.browserLocalPersistence);

      if (payload.useEmulator && payload.emulators) {
        try {
          if (payload.emulators.authUrl) {
            authMod.connectAuthEmulator(_auth, payload.emulators.authUrl, { disableWarnings: true });
          }
          if (payload.emulators.firestoreHost) {
            fsMod.connectFirestoreEmulator(
              _db,
              payload.emulators.firestoreHost,
              payload.emulators.firestorePort || 8085
            );
          }
        } catch {
          /* already connected */
        }
      }

      _setSyncState("ready");
      return { ready: true, ..._meta };
    } catch (err) {
      _meta = {
        configured: false,
        useEmulator: false,
        projectId: null,
        error: err.message || String(err),
        syncState: "offline",
      };
      return { ready: false, ..._meta };
    }
  })();
  return _initPromise;
}

export function getFirebaseAuth() {
  return _auth;
}

export function getFirestoreDb() {
  return _db;
}

export function getFirestoreModule() {
  return _fsMod;
}

export async function getIdToken(forceRefresh = false) {
  await initFirebaseClient();
  if (!_auth || !_auth.currentUser) return null;
  try {
    return await _auth.currentUser.getIdToken(forceRefresh);
  } catch {
    return null;
  }
}

export async function waitForInitialAuth() {
  await initFirebaseClient();
  if (!_auth || !_authMod) return null;
  return new Promise((resolve) => {
    const unsub = _authMod.onAuthStateChanged(_auth, (user) => {
      unsub();
      resolve(user || null);
    });
  });
}

export async function signInWithCustomTokenSafe(customToken) {
  clearListeners();
  await initFirebaseClient();
  if (!_auth || !_authMod) throw new Error("Firebase Authentication is not configured.");
  if (!customToken) throw new Error("Missing authentication token from server.");
  const cred = await _authMod.signInWithCustomToken(_auth, customToken);
  // Ensure fresh custom claims (role, wedding_id) are immediately present in the ID token
  await cred.user.getIdToken(true);
  _setSyncState("ready");
  return cred.user;
}

export async function signOutFirebase() {
  clearListeners();
  await initFirebaseClient();
  if (_auth && _authMod) {
    try {
      await _authMod.signOut(_auth);
    } catch {
      /* ignore */
    }
  }
  _setSyncState(_meta.configured ? "ready" : "offline");
}

/**
 * Subscribe to a Firestore document or collection query with automatic listener tracking & cleanup.
 * Debounces bursts of snapshot events to avoid excessive re-renders and updates live sync indicator.
 */
export function subscribeQuery(buildRefFn, onUpdate, { debounceMs = 180, onError } = {}) {
  if (!_db || !_fsMod) return () => {};
  try {
    const target = buildRefFn(_db, _fsMod);
    if (!target) return () => {};
    let timer = null;
    let first = true;
    const unsub = _fsMod.onSnapshot(
      target,
      (snapshot) => {
        _setSyncState("live");
        // Skip the very first snapshot when initial REST load already painted the UI
        if (first) {
          first = false;
          return;
        }
        clearTimeout(timer);
        timer = setTimeout(() => onUpdate(snapshot), debounceMs);
      },
      (err) => {
        _setSyncState("error");
        console.warn("[WedWise Realtime]", err?.code || err?.message || err);
        if (onError) onError(err);
      }
    );
    return registerListener(() => {
      clearTimeout(timer);
      unsub();
    });
  } catch (err) {
    _setSyncState("error");
    if (onError) onError(err);
    return () => {};
  }
}
