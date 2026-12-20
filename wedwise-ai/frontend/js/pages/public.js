import { api, downloadAuthFile, fetchAuthBlobUrl } from "../api.js";
import { signInWithCustomTokenSafe } from "../firebase.js";
import { bindNavbar, renderNavbar } from "../layout.js";
import { setAuth, state } from "../state.js";
import { esc, icons, showToast } from "../ui.js";

function fbConfigNotice() {
  if (state.firebaseConfigured) return "";
  return `
    <div class="alert alert-warn text-sm" role="status">
      <div><strong>Firebase Setup Pending:</strong> Copy <code>.env.example</code> to <code>.env</code> and configure your Firebase project credentials before signing in or registering.</div>
    </div>
  `;
}

export function renderLanding(root, navigate) {
  root.innerHTML = `
    ${renderNavbar()}
    <section class="hero">
      <div class="container">
        <div class="hero-card">
          ${fbConfigNotice()}
          <span class="eyebrow">${icons.spark} Smart Wedding Seating Planner</span>
          <h1>Effortless Elegance for Every <em>Celebration Seat</em></h1>
          <div class="floral-divider">✦</div>
          <p class="hero-sub">
            WedWise AI orchestrates wedding receptions and marriage ceremonies with intelligent
            seating allocation, dedicated wheelchair & priority zones, instant QR check-in,
            overflow alerts, and table damage recovery — synchronized in real time with Firebase.
          </p>
          <div class="hero-actions">
            <a class="btn btn-primary btn-lg" href="#/organiser/login">${icons.rings} Organiser Login</a>
            <a class="btn btn-dark btn-lg" href="#/guest/register">${icons.qr} Guest Registration & QR</a>
            <a class="btn btn-outline btn-lg" href="#/guest/login">Guest Sign In</a>
          </div>
          <p class="text-xs text-muted mt-3">
            Separate Firebase Auth portals for organisers and guests &middot; Backend-verified Wedding Codes &middot; Strict wedding data isolation
          </p>
        </div>
      </div>
    </section>

    <section class="section">
      <div class="container">
        <div class="grid-3">
          <div class="card card-hover card-gold">
            <div class="icon-badge">${icons.spark}</div>
            <h3 style="font-size:1.22rem;">AI Seating Engine</h3>
            <p class="text-sm text-muted mt-1">Balances party sizes, family grouping, priority front-row seating, wheelchair access, and strict table capacities without a single double-booking.</p>
          </div>
          <div class="card card-hover card-blush">
            <div class="icon-badge">${icons.qr}</div>
            <h3 style="font-size:1.22rem;">Real-Time QR Check-In</h3>
            <p class="text-sm text-muted mt-1">Every registered guest gets a scannable QR pass backed by Firestore. Check-ins and table moves sync instantaneously across devices.</p>
          </div>
          <div class="card card-hover card-gold">
            <div class="icon-badge">${icons.alert}</div>
            <h3 style="font-size:1.22rem;">Overflow & Damage Alerts</h3>
            <p class="text-sm text-muted mt-1">Walk-in surges trigger approval-gated emergency tables, while damaged tables raise immediate red alerts with validated reassignment plans.</p>
          </div>
        </div>
      </div>
    </section>

    <footer class="footer">
      <div class="container flex items-center justify-between flex-wrap gap-2">
        <div><strong style="font-family:var(--font-serif);color:var(--charcoal);">WedWise <span style="color:var(--gold-dark);">AI</span></strong> — Smart Wedding Seating Planner</div>
        <div>Powered by Firebase Auth &amp; Cloud Firestore</div>
      </div>
    </footer>
  `;
  bindNavbar(navigate);
}

export function renderOrganiserLogin(root, navigate) {
  root.innerHTML = `
    ${renderNavbar()}
    <div class="auth-shell">
      <div class="auth-card">
        <div class="auth-header">
          <span class="eyebrow">${icons.rings} Organiser Portal</span>
          <h1>Organiser Sign In</h1>
          <p>Access Reception, Marriage seating, QR Check-In, and Gift Ideas.</p>
        </div>
        ${fbConfigNotice()}
        <div id="ol-err"></div>
        <form id="ol-form" novalidate>
          <div class="form-group">
            <label class="form-label" for="ol-email">Email Address</label>
            <input class="form-input" id="ol-email" type="email" required placeholder="organiser@wedding.com" />
          </div>
          <div class="form-group">
            <label class="form-label" for="ol-pass">Password</label>
            <input class="form-input" id="ol-pass" type="password" required placeholder="Enter password" />
          </div>
          <div class="form-group">
            <label class="form-label" for="ol-code">Wedding Organiser Code <span class="text-muted">(optional if hosting one event)</span></label>
            <input class="form-input" id="ol-code" type="text" placeholder="e.g. WED-2026-A82K9" style="text-transform:uppercase;" />
          </div>
          <button class="btn btn-primary btn-block" id="ol-btn" type="submit">Sign In to Organiser Console</button>
        </form>
        <p class="text-center text-sm text-muted mt-3">
          Setting up a new wedding? <a href="#/organiser/register" style="color:var(--gold-dark);font-weight:700;">Create Wedding Event</a><br/>
          Are you a guest? <a href="#/guest/login" style="color:var(--blush-text);font-weight:600;">Go to Guest Portal</a>
        </p>
      </div>
    </div>
  `;
  bindNavbar(navigate);

  document.getElementById("ol-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const err = document.getElementById("ol-err");
    const btn = document.getElementById("ol-btn");
    err.innerHTML = "";
    btn.disabled = true;
    try {
      const res = await api.organiserLogin({
        email: document.getElementById("ol-email").value.trim(),
        password: document.getElementById("ol-pass").value,
        wedding_code: document.getElementById("ol-code").value.trim().toUpperCase(),
      });
      await signInWithCustomTokenSafe(res.custom_token);
      setAuth({ authenticated: true, role: res.role, user: res.user, wedding: res.wedding });
      showToast(`Welcome back, ${res.user.full_name}!`);
      navigate("#/reception/overview");
    } catch (ex) {
      err.innerHTML = `<div class="alert alert-error">${esc(ex.message)}</div>`;
    } finally {
      btn.disabled = false;
    }
  });
}

export function renderOrganiserRegister(root, navigate) {
  root.innerHTML = `
    ${renderNavbar()}
    <div class="auth-shell">
      <div class="auth-card wide">
        <div class="auth-header">
          <span class="eyebrow">${icons.rings} New Wedding Setup</span>
          <h1>Create Wedding Event & Organiser Account</h1>
          <p>A unique Wedding Organiser Code (e.g. <code>WED-2026-A82K9</code>) will be generated and stored in Firestore.</p>
        </div>
        ${fbConfigNotice()}
        <div id="or-err"></div>
        <form id="or-form" novalidate>
          <div class="form-row-3">
            <div class="form-group">
              <label class="form-label" for="or-name">Organiser Name</label>
              <input class="form-input" id="or-name" required placeholder="e.g. Meera Krishnan" />
            </div>
            <div class="form-group">
              <label class="form-label" for="or-email">Email Address</label>
              <input class="form-input" id="or-email" type="email" required placeholder="host@example.com" />
            </div>
            <div class="form-group">
              <label class="form-label" for="or-phone">Phone Number</label>
              <input class="form-input" id="or-phone" type="tel" required placeholder="+91 98400 77881" />
            </div>
          </div>
          <div class="form-row-3">
            <div class="form-group">
              <label class="form-label" for="or-pass">Password</label>
              <input class="form-input" id="or-pass" type="password" required placeholder="Min. 8 chars & 1 number" />
            </div>
            <div class="form-group">
              <label class="form-label" for="or-wname">Wedding Name</label>
              <input class="form-input" id="or-wname" required placeholder="The Royal Ivory Celebration" />
            </div>
            <div class="form-group">
              <label class="form-label" for="or-couple">Couple's Names</label>
              <input class="form-input" id="or-couple" required placeholder="Aarav & Kavya" />
            </div>
          </div>
          <div class="form-row-3">
            <div class="form-group">
              <label class="form-label" for="or-wdate">Marriage Date</label>
              <input class="form-input" id="or-wdate" type="date" required value="2026-12-27" />
            </div>
            <div class="form-group">
              <label class="form-label" for="or-rdate">Reception Date</label>
              <input class="form-input" id="or-rdate" type="date" required value="2026-12-27" />
            </div>
            <div class="form-group">
              <label class="form-label" for="or-cap">Total Seating Capacity</label>
              <input class="form-input" id="or-cap" type="number" min="8" value="80" />
            </div>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label class="form-label" for="or-mvenue">Marriage Venue</label>
              <input class="form-input" id="or-mvenue" required placeholder="Lotus Courtyard Mandapam" />
            </div>
            <div class="form-group">
              <label class="form-label" for="or-rvenue">Reception Venue</label>
              <input class="form-input" id="or-rvenue" required placeholder="Grand Ballroom, The Leela Palace" />
            </div>
          </div>
          <div class="form-row-3">
            <div class="form-group">
              <label class="form-label" for="or-tables">Number of Tables</label>
              <input class="form-input" id="or-tables" type="number" min="1" max="40" value="8" />
            </div>
            <div class="form-group">
              <label class="form-label" for="or-seats">Seats per Table</label>
              <input class="form-input" id="or-seats" type="number" min="2" max="20" value="8" />
            </div>
            <div class="form-group">
              <label class="form-label" for="or-wc">Wheelchair Spaces</label>
              <input class="form-input" id="or-wc" type="number" min="0" max="40" value="4" />
            </div>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label class="form-label" for="or-em">Emergency / Additional Tables</label>
              <input class="form-input" id="or-em" type="number" min="0" max="10" value="2" />
            </div>
            <div class="form-group">
              <label class="form-label" for="or-gifts">Wedding Gift Preference Note</label>
              <input class="form-input" id="or-gifts" placeholder="Optional note displayed above your gift ideas list" />
            </div>
          </div>
          <button class="btn btn-primary btn-block" id="or-btn" type="submit">Create Wedding & Generate Unique Code</button>
        </form>
      </div>
    </div>
  `;
  bindNavbar(navigate);

  document.getElementById("or-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const err = document.getElementById("or-err");
    const btn = document.getElementById("or-btn");
    err.innerHTML = "";
    btn.disabled = true;
    try {
      const res = await api.organiserRegister({
        full_name: document.getElementById("or-name").value.trim(),
        email: document.getElementById("or-email").value.trim(),
        phone: document.getElementById("or-phone").value.trim(),
        password: document.getElementById("or-pass").value,
        wedding_name: document.getElementById("or-wname").value.trim(),
        couple_names: document.getElementById("or-couple").value.trim(),
        wedding_date: document.getElementById("or-wdate").value,
        reception_date: document.getElementById("or-rdate").value,
        marriage_venue: document.getElementById("or-mvenue").value.trim(),
        reception_venue: document.getElementById("or-rvenue").value.trim(),
        total_capacity: Number(document.getElementById("or-cap").value),
        normal_tables_count: Number(document.getElementById("or-tables").value),
        seats_per_table: Number(document.getElementById("or-seats").value),
        wheelchair_spaces: Number(document.getElementById("or-wc").value),
        emergency_tables_count: Number(document.getElementById("or-em").value),
        gift_notes: document.getElementById("or-gifts").value.trim(),
      });
      await signInWithCustomTokenSafe(res.custom_token);
      setAuth({ authenticated: true, role: res.role, user: res.user, wedding: res.wedding });
      showToast(`Wedding created! Your code is ${res.wedding.wedding_code}`);
      navigate("#/reception/overview");
    } catch (ex) {
      err.innerHTML = `<div class="alert alert-error">${esc(ex.message)}</div>`;
    } finally {
      btn.disabled = false;
    }
  });
}

export function renderGuestLogin(root, navigate) {
  root.innerHTML = `
    ${renderNavbar()}
    <div class="auth-shell">
      <div class="auth-card">
        <div class="auth-header">
          <span class="eyebrow">${icons.qr} Guest Portal</span>
          <h1>Guest Sign In</h1>
          <p>View your QR entrance pass, live assigned table, venues, and optional gift ideas.</p>
        </div>
        ${fbConfigNotice()}
        <div id="gl-err"></div>
        <form id="gl-form" novalidate>
          <div class="form-group">
            <label class="form-label" for="gl-code">Wedding Code</label>
            <input class="form-input" id="gl-code" required placeholder="e.g. WED-2026-A82K9" style="text-transform:uppercase;" />
          </div>
          <div class="form-group">
            <label class="form-label" for="gl-id">Invitation ID or Mobile Number</label>
            <input class="form-input" id="gl-id" required placeholder="e.g. INV-101 or 9840100001" />
          </div>
          <div class="form-group">
            <label class="form-label" for="gl-pass">Password</label>
            <input class="form-input" id="gl-pass" type="password" required placeholder="Enter password" />
          </div>
          <button class="btn btn-primary btn-block" id="gl-btn" type="submit">Open My Guest Pass</button>
        </form>
        <p class="text-center text-sm text-muted mt-3">
          Haven't registered yet? <a href="#/guest/register" style="color:var(--gold-dark);font-weight:700;">Register & Get QR Code</a>
        </p>
      </div>
    </div>
  `;
  bindNavbar(navigate);

  document.getElementById("gl-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const err = document.getElementById("gl-err");
    const btn = document.getElementById("gl-btn");
    err.innerHTML = "";
    btn.disabled = true;
    try {
      const res = await api.guestLogin({
        wedding_code: document.getElementById("gl-code").value.trim().toUpperCase(),
        identifier: document.getElementById("gl-id").value.trim(),
        password: document.getElementById("gl-pass").value,
      });
      await signInWithCustomTokenSafe(res.custom_token);
      setAuth({ authenticated: true, role: res.role, user: res.user, wedding: res.wedding });
      showToast(`Welcome, ${res.user.full_name}!`);
      navigate("#/guest/dashboard");
    } catch (ex) {
      err.innerHTML = `<div class="alert alert-error">${esc(ex.message)}</div>`;
    } finally {
      btn.disabled = false;
    }
  });
}

export function renderGuestRegister(root, navigate) {
  root.innerHTML = `
    ${renderNavbar()}
    <div class="auth-shell">
      <div class="auth-card wide">
        <div class="auth-header">
          <span class="eyebrow">${icons.qr} Guest Registration</span>
          <h1>RSVP & Receive Your Entrance QR Code</h1>
          <p>Enter the organiser's unique Wedding Code (verified on the backend) to confirm attendance and accessibility needs.</p>
        </div>
        ${fbConfigNotice()}
        <div id="gr-err"></div>
        <form id="gr-form" novalidate>
          <div class="form-group">
            <label class="form-label" for="gr-code">Organiser's Unique Wedding Code</label>
            <div class="input-inline">
              <input class="form-input" id="gr-code" required placeholder="e.g. WED-2026-A82K9" style="text-transform:uppercase;" />
              <button type="button" class="btn btn-outline" id="verify-wcode">Verify</button>
            </div>
            <div id="wcode-status" class="mt-1"></div>
          </div>
          <div class="form-row-3">
            <div class="form-group">
              <label class="form-label" for="gr-name">Full Name</label>
              <input class="form-input" id="gr-name" required placeholder="Your full name" />
            </div>
            <div class="form-group">
              <label class="form-label" for="gr-inv">Guest / Invitation ID</label>
              <input class="form-input" id="gr-inv" required placeholder="e.g. INV-205" style="text-transform:uppercase;" />
            </div>
            <div class="form-group">
              <label class="form-label" for="gr-phone">Mobile Number</label>
              <input class="form-input" id="gr-phone" type="tel" required placeholder="10-digit mobile number" />
            </div>
          </div>
          <div class="form-row-3">
            <div class="form-group">
              <label class="form-label" for="gr-pass">Create Password</label>
              <input class="form-input" id="gr-pass" type="password" required placeholder="Min. 8 chars & 1 number" />
            </div>
            <div class="form-group">
              <label class="form-label" for="gr-att">People Attending (incl. you)</label>
              <input class="form-input" id="gr-att" type="number" min="1" max="20" value="2" />
            </div>
            <div class="form-group">
              <label class="form-label" for="gr-fam">Accompanying Family Members</label>
              <input class="form-input" id="gr-fam" type="number" min="0" max="19" value="1" />
            </div>
          </div>

          <div class="form-group">
            <label class="form-label">Will any physically challenged or wheelchair-dependent persons be attending?</label>
            <div class="flex gap-3 mt-1">
              <label class="flex items-center gap-1" style="cursor:pointer;"><input type="radio" name="wc_flag" value="no" checked /> No</label>
              <label class="flex items-center gap-1" style="cursor:pointer;"><input type="radio" name="wc_flag" value="yes" /> Yes — show accessibility details</label>
            </div>
          </div>

          <div id="wc-extra" class="conditional-panel" style="display:none;">
            <div class="font-semibold text-sm mb-2" style="color:var(--seat-blue);">${icons.wheelchair} Accessibility & Wheelchair Assistance Details</div>
            <div class="form-row">
              <div class="form-group">
                <label class="form-label" for="gr-wc-count">Number of Wheelchair Users</label>
                <input class="form-input" id="gr-wc-count" type="number" min="1" max="10" value="1" />
              </div>
              <div class="form-group">
                <label class="form-label" for="gr-ast-count">People Requiring Assistance</label>
                <input class="form-input" id="gr-ast-count" type="number" min="0" max="10" value="1" />
              </div>
            </div>
            <div class="form-row">
              <div class="form-group" style="margin-bottom:0;">
                <label class="form-label" for="gr-acc-names">Names of Those Guests</label>
                <input class="form-input" id="gr-acc-names" placeholder="e.g. Mrs. Kamala Devi" />
              </div>
              <div class="form-group" style="margin-bottom:0;">
                <label class="form-label" for="gr-acc-notes">Additional Accessibility Requirements</label>
                <input class="form-input" id="gr-acc-notes" placeholder="e.g. step-free ramp near entrance" />
              </div>
            </div>
          </div>

          <div class="form-row-3">
            <div class="form-group">
              <label class="form-label" for="gr-food">Food Preference <span class="text-muted">(optional)</span></label>
              <select class="form-select" id="gr-food">
                <option>Vegetarian</option>
                <option>Non-Vegetarian</option>
                <option>Jain Vegetarian</option>
                <option>Vegan</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label" for="gr-group">Family / Group Name</label>
              <input class="form-input" id="gr-group" placeholder="e.g. Sharma Family" />
            </div>
            <div class="form-group">
              <label class="form-label" for="gr-pref">Seating Preference</label>
              <input class="form-input" id="gr-pref" placeholder="e.g. near bride's family" />
            </div>
          </div>

          <button class="btn btn-primary btn-block" id="gr-btn" type="submit">${icons.qr} Complete Registration & Generate QR Pass</button>
        </form>
      </div>
    </div>
  `;
  bindNavbar(navigate);

  document.querySelectorAll('input[name="wc_flag"]').forEach((r) => {
    r.addEventListener("change", () => {
      const show = document.querySelector('input[name="wc_flag"]:checked')?.value === "yes";
      document.getElementById("wc-extra").style.display = show ? "block" : "none";
    });
  });

  document.getElementById("verify-wcode")?.addEventListener("click", async () => {
    const box = document.getElementById("wcode-status");
    try {
      const res = await api.validateWeddingCode(document.getElementById("gr-code").value.trim().toUpperCase());
      box.innerHTML = `<div class="alert alert-success text-xs" style="margin:0.35rem 0 0;">Verified: <strong>${esc(res.wedding.couple_names)}</strong> — ${esc(res.wedding.wedding_name)}</div>`;
    } catch (ex) {
      box.innerHTML = `<div class="alert alert-error text-xs" style="margin:0.35rem 0 0;">${esc(ex.message)}</div>`;
    }
  });

  document.getElementById("gr-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const err = document.getElementById("gr-err");
    const btn = document.getElementById("gr-btn");
    err.innerHTML = "";
    btn.disabled = true;
    const hasWc = document.querySelector('input[name="wc_flag"]:checked')?.value === "yes";
    try {
      const res = await api.guestRegister({
        wedding_code: document.getElementById("gr-code").value.trim().toUpperCase(),
        full_name: document.getElementById("gr-name").value.trim(),
        invitation_id: document.getElementById("gr-inv").value.trim().toUpperCase(),
        phone: document.getElementById("gr-phone").value.trim(),
        password: document.getElementById("gr-pass").value,
        attending_count: Number(document.getElementById("gr-att").value),
        family_count: Number(document.getElementById("gr-fam").value),
        has_wheelchair: hasWc,
        wheelchair_count: hasWc ? Number(document.getElementById("gr-wc-count").value) : 0,
        assistance_count: hasWc ? Number(document.getElementById("gr-ast-count").value) : 0,
        accessible_guest_names: hasWc ? document.getElementById("gr-acc-names").value.trim() : "",
        accessibility_notes: hasWc ? document.getElementById("gr-acc-notes").value.trim() : "",
        food_preference: document.getElementById("gr-food").value,
        group_name: document.getElementById("gr-group").value.trim(),
        family_seating_pref: document.getElementById("gr-pref").value.trim(),
      });
      await signInWithCustomTokenSafe(res.custom_token);
      setAuth({ authenticated: true, role: res.role, user: res.user, wedding: res.wedding });
      let qrBlobUrl = "";
      try {
        qrBlobUrl = await fetchAuthBlobUrl(res.user.qr_url);
      } catch { /* fallback message */ }

      root.innerHTML = `
        ${renderNavbar()}
        <div class="auth-shell">
          <div class="auth-card text-center">
            <span class="eyebrow">Registration Confirmed</span>
            <h1 class="mt-2">Welcome, ${esc(res.user.full_name)}!</h1>
            <p class="text-muted text-sm mt-1">
              Registration ID: <strong>${esc(res.user.registration_id)}</strong> &middot; ${res.user.attending_count} attendee(s)
            </p>
            <div class="qr-frame mt-3">
              ${qrBlobUrl ? `<img src="${qrBlobUrl}" alt="Entrance QR code for ${esc(res.user.registration_id)}" width="230" height="230" />` : `<div class="text-xs text-muted">Open Guest Portal to view your QR pass.</div>`}
            </div>
            <p class="text-sm mt-3" style="color:var(--ink);">
              <strong>Important:</strong> Please download and save this QR code. It will be scanned at the wedding entrance to instantly show your assigned table and seat numbers.
            </p>
            <div class="flex gap-2 flex-wrap mt-3" style="justify-content:center;">
              <button class="btn btn-primary" id="dl-qr-btn">Download QR Code (SVG)</button>
              <a class="btn btn-outline" href="#/guest/dashboard">Go to Guest Portal</a>
            </div>
          </div>
        </div>
      `;
      bindNavbar(navigate);
      document.getElementById("dl-qr-btn")?.addEventListener("click", () =>
        downloadAuthFile(res.user.qr_download_url, `wedwise-qr-${res.user.registration_id}.svg`)
      );
      showToast("Registration saved to Firestore! Download your entrance QR code.");
    } catch (ex) {
      err.innerHTML = `<div class="alert alert-error">${esc(ex.message)}</div>`;
    } finally {
      btn.disabled = false;
    }
  });
}
