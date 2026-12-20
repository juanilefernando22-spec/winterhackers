import { api } from "./api.js";
import { clearListeners, initFirebaseClient, waitForInitialAuth } from "./firebase.js";
import { renderGiftsPage } from "./pages/gifts.js";
import { renderGuestDashboard } from "./pages/guest.js";
import {
  renderAIAllocation,
  renderAnnouncementsPage,
  renderCheckInPage,
  renderDamageAlertsPage,
  renderEmergencyPage,
  renderGuestManagement,
  renderMarriageDetails,
  renderReceptionOverview,
  renderSeatingMap,
} from "./pages/organiser.js";
import {
  renderGuestLogin,
  renderGuestRegister,
  renderLanding,
  renderOrganiserLogin,
  renderOrganiserRegister,
} from "./pages/public.js";
import { setAuth, state } from "./state.js";

const root = document.getElementById("app");

function navigate(hashPath) {
  if (window.location.hash !== hashPath) {
    window.location.hash = hashPath;
  } else {
    route();
  }
}

function requireRole(expected) {
  if (!state.authenticated) {
    navigate(expected === "organiser" ? "#/organiser/login" : "#/guest/login");
    return false;
  }
  if (state.role !== expected) {
    navigate(state.role === "organiser" ? "#/reception/overview" : "#/guest/dashboard");
    return false;
  }
  return true;
}

function route() {
  clearListeners();
  const path = (window.location.hash || "#/").replace(/^#/, "").split("#")[0] || "/";
  document.body.classList.toggle("scene-home", path === "/");
  window.scrollTo({ top: 0, behavior: "instant" });

  // Public pages
  if (path === "/") return renderLanding(root, navigate);
  if (path === "/organiser/login") return renderOrganiserLogin(root, navigate);
  if (path === "/organiser/register") return renderOrganiserRegister(root, navigate);
  if (path === "/guest/login") return renderGuestLogin(root, navigate);
  if (path === "/guest/register") return renderGuestRegister(root, navigate);

  // Guest portal
  if (path === "/guest/dashboard") {
    if (!requireRole("guest")) return;
    return renderGuestDashboard(root, navigate);
  }

  // Shared Gift Ideas page (editable by organiser, read-only for guest)
  if (path === "/gifts") {
    if (!state.authenticated) return navigate("#/guest/login");
    return renderGiftsPage(root, navigate);
  }

  // Organiser — Section 1: RECEPTION
  if (path === "/reception/overview") { if (!requireRole("organiser")) return; return renderReceptionOverview(root, navigate); }
  if (path === "/reception/guests") { if (!requireRole("organiser")) return; return renderGuestManagement(root, navigate); }
  if (path === "/reception/checkin") { if (!requireRole("organiser")) return; return renderCheckInPage(root, navigate); }
  if (path === "/reception/allocate") { if (!requireRole("organiser")) return; return renderAIAllocation(root, navigate); }
  if (path === "/reception/map") { if (!requireRole("organiser")) return; return renderSeatingMap(root, "reception", navigate); }
  if (path === "/reception/emergency") { if (!requireRole("organiser")) return; return renderEmergencyPage(root, navigate); }
  if (path === "/reception/damage") { if (!requireRole("organiser")) return; return renderDamageAlertsPage(root, navigate); }

  // Organiser — Section 2: MARRIAGE
  if (path === "/marriage/details") { if (!requireRole("organiser")) return; return renderMarriageDetails(root, navigate); }
  if (path === "/marriage/map") { if (!requireRole("organiser")) return; return renderSeatingMap(root, "marriage", navigate); }
  if (path === "/marriage/announcements") { if (!requireRole("organiser")) return; return renderAnnouncementsPage(root, navigate); }

  navigate("#/");
}

async function bootstrap() {
  const fbStatus = await initFirebaseClient();
  state.firebaseConfigured = fbStatus.configured;
  state.useEmulator = fbStatus.useEmulator;

  if (fbStatus.ready) {
    try {
      const fbUser = await waitForInitialAuth();
      if (fbUser) {
        const me = await api.me();
        setAuth(me);
      } else {
        setAuth({ authenticated: false });
      }
    } catch {
      setAuth({ authenticated: false });
    }
  } else {
    setAuth({ authenticated: false });
  }

  window.addEventListener("hashchange", route);
  route();
}

bootstrap();
