import { useEffect, useState } from "react";
import { api } from "../api";

function initials(name = "") {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() || "")
    .join("") || "V2";
}

// Avatars can appear in the header, page body and lists at the same time. Keep
// one object URL per stored photo so the image is downloaded once.
const cache = new Map();

function avatarUrl(photo) {
  if (!cache.has(photo)) {
    const request = api.avatarBlob()
      .then((blob) => URL.createObjectURL(blob))
      .catch((error) => {
        cache.delete(photo);
        throw error;
      });
    cache.set(photo, request);
  }
  return cache.get(photo);
}

function remoteAvatarUrl(user, loadPhoto) {
  const key = `user:${user.id}:${user.profile_photo}`;
  if (!cache.has(key)) {
    const request = loadPhoto(user)
      .then((blob) => URL.createObjectURL(blob))
      .catch((error) => {
        cache.delete(key);
        throw error;
      });
    cache.set(key, request);
  }
  return cache.get(key);
}

export default function Avatar({ user, size = 38, className = "", loadPhoto }) {
  const [src, setSrc] = useState(null);
  const photo = user?.profile_photo;

  useEffect(() => {
    if (!photo) { setSrc(null); return undefined; }
    let active = true;
    (loadPhoto ? remoteAvatarUrl(user, loadPhoto) : avatarUrl(photo))
      .then((url) => { if (active) setSrc(url); })
      .catch(() => { if (active) setSrc(null); });
    return () => { active = false; };
  }, [photo, user?.id, loadPhoto]);

  return (
    <span
      className={`avatar ${className}`.trim()}
      style={{ width: size, height: size, fontSize: Math.round(size * 0.36) }}
      aria-hidden="true"
    >
      {src
        ? <img src={src} alt="" />
        : <span className="avatar-initials">{initials(user?.full_name)}</span>}
    </span>
  );
}
