export const state = {
  authenticated: false,
  role: null,
  user: null,
  wedding: null,
  firebaseConfigured: false,
  useEmulator: false,
  giftCategories: [
    "Home Appliances",
    "Kitchen Equipment",
    "Furniture",
    "Gift Vouchers",
    "Home Decoration Items",
    "Custom Gifts",
  ],
};

export function setAuth(data) {
  state.authenticated = Boolean(data && data.authenticated);
  state.role = data?.role || null;
  state.user = data?.user || null;
  state.wedding = data?.wedding || null;
}
