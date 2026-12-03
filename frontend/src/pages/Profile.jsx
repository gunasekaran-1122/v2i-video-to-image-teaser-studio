import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth.jsx";
import Avatar from "../components/Avatar.jsx";
import { AlertIcon, CameraIcon, CheckIcon, MailIcon } from "../components/Icons.jsx";
import { MAX_PHOTO_MB, validatePhotoFile } from "../photo.js";
import { fmtDate } from "../util";

export default function Profile() {
  const { user, refreshUser } = useAuth();
  const fileInput = useRef(null);
  const [name, setName] = useState(user.full_name);
  const [nameBusy, setNameBusy] = useState(false);
  const [nameError, setNameError] = useState("");
  const [nameSuccess, setNameSuccess] = useState("");
  const [photo, setPhoto] = useState(null);
  const [preview, setPreview] = useState("");
  const [photoBusy, setPhotoBusy] = useState(false);
  const [photoError, setPhotoError] = useState("");
  const [photoSuccess, setPhotoSuccess] = useState("");

  useEffect(() => { setName(user.full_name); }, [user.full_name]);
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  const saveName = async (event) => {
    event.preventDefault();
    setNameError("");
    setNameSuccess("");
    if (name.trim().length < 2) { setNameError("Enter your full name."); return; }
    setNameBusy(true);
    try {
      await api.updateProfile({ full_name: name.trim() });
      await refreshUser();
      setNameSuccess("Your name has been updated.");
    } catch (err) {
      setNameError(err.message);
    } finally {
      setNameBusy(false);
    }
  };

  const choosePhoto = (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setPhotoError("");
    setPhotoSuccess("");
    const problem = validatePhotoFile(file);
    if (problem) { setPhotoError(problem); return; }
    if (preview) URL.revokeObjectURL(preview);
    setPhoto(file);
    setPreview(URL.createObjectURL(file));
  };

  const cancelPhoto = () => {
    if (preview) URL.revokeObjectURL(preview);
    setPhoto(null);
    setPreview("");
    setPhotoError("");
  };

  const savePhoto = async () => {
    if (!photo) return;
    setPhotoBusy(true);
    setPhotoError("");
    setPhotoSuccess("");
    try {
      await api.uploadPhoto(photo);
      await refreshUser();
      cancelPhoto();
      setPhotoSuccess("Your profile photo has been updated.");
    } catch (err) {
      setPhotoError(err.message);
    } finally {
      setPhotoBusy(false);
    }
  };

  const removePhoto = async () => {
    setPhotoBusy(true);
    setPhotoError("");
    setPhotoSuccess("");
    try {
      await api.deletePhoto();
      await refreshUser();
      cancelPhoto();
      setPhotoSuccess("Your profile photo has been removed.");
    } catch (err) {
      setPhotoError(err.message);
    } finally {
      setPhotoBusy(false);
    }
  };

  return (
    <>
      <div className="top">
        <div>
          <h1>Your profile</h1>
          <div className="mut">Manage your account details and profile photo.</div>
        </div>
      </div>

      <div className="profile-grid">
        <section className="card profile-card">
          <h2>Profile photo</h2>
          <div className="profile-photo-row">
            <div className="profile-avatar">
              {preview
                ? <img src={preview} alt="New profile photo preview" />
                : <Avatar user={user} size={104} />}
            </div>
            <div className="profile-photo-copy">
              <p className="mut small">
                A clear square photo works best. JPG, PNG or WebP up to {MAX_PHOTO_MB} MB.
              </p>
              <div className="profile-photo-actions">
                <button type="button" className="btn o sm" onClick={() => fileInput.current?.click()}>
                  <CameraIcon size={16} /> {photo ? "Change selection" : user.profile_photo ? "Replace photo" : "Upload photo"}
                </button>
                {photo && (
                  <button type="button" className="btn sm" onClick={savePhoto} disabled={photoBusy}>
                    {photoBusy ? "Saving…" : "Save photo"}
                  </button>
                )}
                {photo && (
                  <button type="button" className="btn o sm" onClick={cancelPhoto} disabled={photoBusy}>
                    Cancel
                  </button>
                )}
                {!photo && user.profile_photo && (
                  <button type="button" className="btn o sm" onClick={removePhoto} disabled={photoBusy}>
                    Remove
                  </button>
                )}
              </div>
              <input
                ref={fileInput}
                type="file"
                accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                onChange={choosePhoto}
                hidden
              />
              {photoError && <div className="auth-alert auth-alert-error profile-alert" role="alert"><AlertIcon size={18} /><div>{photoError}</div></div>}
              {photoSuccess && <div className="auth-alert auth-alert-success profile-alert" role="status">{photoSuccess}</div>}
            </div>
          </div>
        </section>

        <section className="card profile-card">
          <h2>Account details</h2>
          <div className="profile-detail">
            <span className="profile-detail-label">Email address</span>
            <span className="profile-detail-value">{user.email}</span>
            <span className={`pill ${user.is_email_verified ? "ok" : "go"}`}>
              {user.is_email_verified ? "Verified" : "Unverified"}
            </span>
          </div>
          <div className="profile-detail">
            <span className="profile-detail-label">Member since</span>
            <span className="profile-detail-value">{fmtDate(user.created_at)}</span>
          </div>
          <div className="profile-detail">
            <span className="profile-detail-label">Email status</span>
            <span className="mut small">
              <MailIcon size={14} /> Your email address is confirmed and protected.
            </span>
          </div>

          <form className="profile-name-form" onSubmit={saveName}>
            <label htmlFor="profile-name">Full name</label>
            <div className="row">
              <input
                id="profile-name"
                value={name}
                onChange={(event) => { setName(event.target.value); setNameError(""); setNameSuccess(""); }}
                autoComplete="name"
                style={{ flex: 1 }}
              />
              <button className="btn sm" type="submit" disabled={nameBusy || name.trim() === user.full_name}>
                {nameBusy ? "Saving…" : "Save name"}
              </button>
            </div>
            {nameError && <p className="field-err">{nameError}</p>}
            {nameSuccess && <p className="inline-ok"><CheckIcon size={14} /> {nameSuccess}</p>}
          </form>
        </section>
      </div>
    </>
  );
}
