import { api } from "../api.js";
import { subscribeQuery } from "../firebase.js";
import { bindNavbar, wrapGuestLayout, wrapOrganiserLayout } from "../layout.js";
import { state } from "../state.js";
import { esc, icons, showModal, showToast } from "../ui.js";

export async function renderGiftsPage(root, navigate) {
  const isOrg = state.role === "organiser";
  const wrap = (html) => (isOrg ? wrapOrganiserLayout("gifts", html) : wrapGuestLayout("gifts", html));
  root.innerHTML = wrap(`<div class="loading-box"><span class="spinner"></span> Loading gift preferences...</div>`);
  bindNavbar(navigate);

  const load = async () => {
    const data = await api.getGifts();
    const cards = data.gifts.length
      ? data.gifts
          .map(
            (g) => `
            <div class="gift-card">
              <div class="gift-thumb">
                ${g.image_url ? `<img src="${esc(g.image_url)}" alt="${esc(g.title)}" />` : `<div style="color:var(--gold-dark);font-size:2.4rem;">🎁</div>`}
              </div>
              <div style="padding:1.1rem;flex:1;display:flex;flex-direction:column;justify-content:space-between;gap:0.65rem;">
                <div>
                  <span class="badge badge-gold">${esc(g.category)}</span>
                  <h3 style="font-size:1.08rem;margin-top:0.5rem;">${esc(g.title)}</h3>
                  <p class="text-xs text-muted mt-1">${esc(g.description || "A thoughtful suggestion for our new home.")}</p>
                </div>
                <div class="flex items-center justify-between flex-wrap gap-2">
                  ${g.optional_link ? `<a href="${esc(g.optional_link)}" target="_blank" rel="noopener" class="text-xs" style="color:var(--gold-dark);font-weight:700;">View Link ↗</a>` : `<span></span>`}
                  ${
                    isOrg
                      ? `<div class="flex gap-1">
                           <button class="btn btn-outline btn-sm edit-gift-btn" data-id="${esc(g.id)}">Edit</button>
                           <button class="btn btn-danger btn-sm del-gift-btn" data-id="${esc(g.id)}">Delete</button>
                         </div>`
                      : ""
                  }
                </div>
              </div>
            </div>
          `
          )
          .join("")
      : `<div class="card text-center text-muted">No gift suggestions have been added yet.</div>`;

    root.innerHTML = wrap(`
      <div class="page-head">
        <div>
          <span class="eyebrow">${icons.gift} Section 3 &middot; Gift Ideas</span>
          <h1 class="mt-2">Wedding Gift Preferences</h1>
          <p>${esc(data.gift_notes || "These are purely optional suggestions to inspire guests who wish to bring a gift — never mandatory.")}</p>
        </div>
        ${isOrg ? `<button class="btn btn-primary" id="add-gift-btn">+ Add Gift Suggestion</button>` : `<span class="badge badge-blush">Optional Suggestions Only</span>`}
      </div>
      <div class="alert alert-info text-sm">
        ${icons.gift} <strong>Kindly Note:</strong> Your presence and warm blessings are the greatest gift. Every item below is strictly an optional suggestion.
      </div>
      <div class="grid-3">${cards}</div>
    `);
    bindNavbar(navigate);

    const openGiftForm = (gift = null) => {
      let imageData = "";
      showModal({
        title: gift ? "Edit Gift Suggestion" : "Add Gift Suggestion",
        confirmLabel: gift ? "Save Changes" : "Add Gift",
        bodyHtml: `
          <div class="form-group">
            <label class="form-label">Gift Name</label>
            <input class="form-input" id="gf-title" value="${esc(gift?.title || "")}" placeholder="e.g. Espresso Maker" />
          </div>
          <div class="form-group">
            <label class="form-label">Category</label>
            <select class="form-select" id="gf-cat">
              ${data.categories.map((c) => `<option value="${esc(c)}" ${gift?.category === c ? "selected" : ""}>${esc(c)}</option>`).join("")}
            </select>
          </div>
          <div class="form-group">
            <label class="form-label">Description</label>
            <textarea class="form-textarea" id="gf-desc" placeholder="Short description...">${esc(gift?.description || "")}</textarea>
          </div>
          <div class="form-group">
            <label class="form-label">Optional Reference Link</label>
            <input class="form-input" id="gf-link" value="${esc(gift?.optional_link || "")}" placeholder="https://..." />
          </div>
          <div class="form-group">
            <label class="form-label">Optional Gift Image (PNG/JPG/WEBP, max 2 MB)</label>
            <input class="form-input" id="gf-file" type="file" accept="image/png,image/jpeg,image/webp,image/gif" />
          </div>
        `,
        onConfirm: async () => {
          const payload = {
            title: document.getElementById("gf-title").value.trim(),
            category: document.getElementById("gf-cat").value,
            description: document.getElementById("gf-desc").value.trim(),
            optional_link: document.getElementById("gf-link").value.trim(),
            ...(imageData ? { image_data: imageData } : {}),
          };
          try {
            if (gift) await api.updateGift(gift.id, payload);
            else await api.createGift(payload);
            showToast(gift ? "Gift updated." : "Gift suggestion added!");
            await load();
            return true;
          } catch (ex) {
            showToast(ex.message, "error");
            return false;
          }
        },
      });
      document.getElementById("gf-file")?.addEventListener("change", (e) => {
        const f = e.target.files?.[0];
        if (!f) return;
        const reader = new FileReader();
        reader.onload = () => { imageData = String(reader.result || ""); };
        reader.readAsDataURL(f);
      });
    };

    document.getElementById("add-gift-btn")?.addEventListener("click", () => openGiftForm(null));
    root.querySelectorAll(".edit-gift-btn").forEach((b) => {
      b.addEventListener("click", () => openGiftForm(data.gifts.find((x) => String(x.id) === b.dataset.id)));
    });
    root.querySelectorAll(".del-gift-btn").forEach((b) => {
      b.addEventListener("click", async () => {
        try {
          await api.deleteGift(b.dataset.id);
          showToast("Gift removed.");
          await load();
        } catch (ex) {
          showToast(ex.message, "error");
        }
      });
    });
  };

  try {
    await load();
    const wid = state.wedding?.id;
    if (wid) {
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "gifts"), () => load().catch(() => {}));
      subscribeQuery((db, fs) => fs.doc(db, "weddings", wid), () => load().catch(() => {}));
    }
  } catch (ex) {
    root.innerHTML = wrap(`<div class="alert alert-error">${esc(ex.message)}</div>`);
    bindNavbar(navigate);
  }
}
