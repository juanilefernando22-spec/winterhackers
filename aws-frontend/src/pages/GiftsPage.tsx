import React, { useCallback, useEffect, useState } from "react";
import { AppShell } from "../components/Layout";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import type { BedrockAdvice, GiftItem } from "../types";

export const GiftsPage: React.FC = () => {
  const { role, wedding, showToast } = useAuth();
  const isOrg = role === "organiser";
  const [gifts, setGifts] = useState<GiftItem[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [giftNotes, setGiftNotes] = useState("");
  const [s3Ready, setS3Ready] = useState(false);
  const [err, setErr] = useState("");
  const [editing, setEditing] = useState<GiftItem | null>(null);
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("Home Appliances");
  const [description, setDescription] = useState("");
  const [optionalLink, setOptionalLink] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [advice, setAdvice] = useState<BedrockAdvice | null>(null);

  const load = useCallback(async () => {
    if (!wedding?.id) return;
    try {
      const res = await api.getGifts(wedding.id);
      setGifts(res.gifts);
      setCategories(res.categories);
      setGiftNotes(res.gift_notes);
      setS3Ready(res.s3_configured);
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Failed to load gifts.");
    }
  }, [wedding?.id]);

  useEffect(() => {
    load();
  }, [load]);

  const openForm = (g: GiftItem | null) => {
    setEditing(g);
    setTitle(g?.title || "");
    setCategory(g?.category || categories[0] || "Home Appliances");
    setDescription(g?.description || "");
    setOptionalLink(g?.optional_link || "");
    setFile(null);
    setOpen(true);
  };

  const saveGift = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!wedding?.id) return;
    try {
      let s3Key: string | undefined = editing?.s3_image_key || undefined;
      if (file) {
        if (!s3Ready) {
          throw new Error("Amazon S3 is not configured on the backend yet. Set S3_BUCKET_NAME to upload images.");
        }
        const pre = await api.presignGiftUpload(wedding.id, file.name, file.type, file.size);
        const putRes = await fetch(pre.upload_url, {
          method: "PUT",
          headers: { "Content-Type": pre.content_type },
          body: file,
        });
        if (!putRes.ok) throw new Error("Failed uploading image to Amazon S3.");
        s3Key = pre.s3_key;
      }
      const payload = {
        title: title.trim(),
        category,
        description: description.trim(),
        optional_link: optionalLink.trim(),
        s3_image_key: s3Key || null,
      };
      if (editing) await api.updateGift(editing.id, payload);
      else await api.createGift(wedding.id, payload);
      setOpen(false);
      showToast(editing ? "Gift updated." : "Gift suggestion added!");
      await load();
    } catch (ex) {
      showToast(ex instanceof Error ? ex.message : "Could not save gift.", "error");
    }
  };

  const askBedrockGifts = async () => {
    if (!wedding?.id) return;
    try {
      const res = await api.getBedrockAdvice(wedding.id, "gifts", "reception");
      setAdvice(res);
    } catch (ex) {
      showToast(ex instanceof Error ? ex.message : "Bedrock not configured.", "error");
    }
  };

  return (
    <AppShell>
      <div className="page-head">
        <div>
          <span className="eyebrow">Section 3 &middot; Gift Ideas</span>
          <h1 className="mt-2">Wedding Gift Preferences</h1>
          <p>{giftNotes || "Purely optional suggestions — never mandatory."}</p>
        </div>
        {isOrg ? (
          <div className="flex gap-2 flex-wrap">
            <button className="btn btn-outline btn-sm" onClick={askBedrockGifts}>AI Gift Ideas (Bedrock)</button>
            <button className="btn btn-primary" onClick={() => openForm(null)}>+ Add Gift Suggestion</button>
          </div>
        ) : (
          <span className="badge badge-blush">Optional Suggestions Only</span>
        )}
      </div>

      {err && <div className="alert alert-error">{err}</div>}
      {advice && (
        <div className="card card-gold mb-3">
          <div className="flex items-center justify-between">
            <h3 style={{ fontSize: "1.1rem" }}>{advice.headline}</h3>
            <span className="badge badge-gold">{advice.model_id}</span>
          </div>
          <p className="text-sm text-muted mt-1">{advice.explanation}</p>
          <ul className="text-sm mt-1" style={{ marginLeft: "1.2rem" }}>
            {advice.recommendations.map((r, i) => <li key={i}>{r}</li>)}
          </ul>
        </div>
      )}

      <div className="grid-3">
        {gifts.length ? (
          gifts.map((g) => (
            <div className="gift-card" key={g.id}>
              <div className="gift-thumb">
                {g.image_url ? <img src={g.image_url} alt={g.title} /> : <div style={{ fontSize: "2.4rem" }}>🎁</div>}
              </div>
              <div style={{ padding: "1.1rem", flex: 1, display: "flex", flexDirection: "column", justifyContent: "space-between", gap: "0.65rem" }}>
                <div>
                  <span className="badge badge-gold">{g.category}</span>
                  <h3 style={{ fontSize: "1.08rem", marginTop: "0.5rem" }}>{g.title}</h3>
                  <p className="text-xs text-muted mt-1">{g.description || "A thoughtful suggestion for our new home."}</p>
                </div>
                <div className="flex items-center justify-between flex-wrap gap-2">
                  {g.optional_link ? (
                    <a href={g.optional_link} target="_blank" rel="noopener noreferrer" className="text-xs" style={{ color: "var(--gold-dark)", fontWeight: 700 }}>
                      View Link ↗
                    </a>
                  ) : <span />}
                  {isOrg && (
                    <div className="flex gap-1">
                      <button className="btn btn-outline btn-sm" onClick={() => openForm(g)}>Edit</button>
                      <button
                        className="btn btn-danger btn-sm"
                        onClick={async () => {
                          await api.deleteGift(g.id);
                          showToast("Gift removed.");
                          await load();
                        }}
                      >
                        Delete
                      </button>
                    </div>
                  )}
                </div>
              </div>
            </div>
          ))
        ) : (
          <div className="card text-center text-muted">No gift suggestions added yet.</div>
        )}
      </div>

      {open && (
        <div className="modal-backdrop" onClick={() => setOpen(false)}>
          <div className="modal-panel" onClick={(e) => e.stopPropagation()}>
            <h3 style={{ fontSize: "1.35rem" }} className="mb-2">{editing ? "Edit Gift Suggestion" : "Add Gift Suggestion"}</h3>
            <form onSubmit={saveGift}>
              <div className="form-group"><label className="form-label">Gift Name</label><input className="form-input" required value={title} onChange={(e) => setTitle(e.target.value)} /></div>
              <div className="form-group">
                <label className="form-label">Category</label>
                <select className="form-select" value={category} onChange={(e) => setCategory(e.target.value)}>
                  {(categories.length ? categories : ["Home Appliances", "Kitchen Equipment", "Furniture", "Gift Vouchers", "Home Decoration Items", "Custom Gifts"]).map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </div>
              <div className="form-group"><label className="form-label">Description</label><textarea className="form-textarea" value={description} onChange={(e) => setDescription(e.target.value)} /></div>
              <div className="form-group"><label className="form-label">Optional Reference Link</label><input className="form-input" value={optionalLink} onChange={(e) => setOptionalLink(e.target.value)} placeholder="https://..." /></div>
              <div className="form-group">
                <label className="form-label">Image (Private S3 Upload, PNG/JPG/WEBP, max 2 MB)</label>
                <input className="form-input" type="file" accept="image/png,image/jpeg,image/webp,image/gif" onChange={(e) => setFile(e.target.files?.[0] || null)} />
                {!s3Ready && <div className="text-xs text-muted mt-1">Note: S3 bucket is not configured yet; text items save to PostgreSQL directly.</div>}
              </div>
              <div className="flex justify-between gap-2 mt-3">
                <button type="button" className="btn btn-outline" onClick={() => setOpen(false)}>Cancel</button>
                <button type="submit" className="btn btn-primary">{editing ? "Save Changes" : "Add Gift"}</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AppShell>
  );
};
