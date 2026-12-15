// Browser-only demo backend for the "Try demo" experience.
//
// The demo never touches the real API: api.js forwards every request here while
// the demo flag is set. Data lives in memory for the tab, so visitors can
// upload, generate, download, rename, and delete without creating an account or
// changing anything on the server.

import { badgeDate, inkOn, isHex, mix, shade } from "./util";

const FLAG = "v2i_demo";
const WELCOME = "v2i_demo_welcome";
const DEMO_BASE = import.meta.env.BASE_URL || "/";

export const DEMO_SHOWCASE_ID = "gen-aurora-hero";

let store = null;
// Fallback flags for browsers where sessionStorage is blocked (private modes),
// so the demo still works for the current tab.
let active = false;
let welcomeSeen = false;

class DemoError extends Error {
  constructor(status, message) {
    super(message);
    this.name = "DemoError";
    this.status = status;
    this.code = null;
  }
}

/* ------------------------------------------------------------------ session */

export function isDemo() {
  if (active) return true;
  try {
    return sessionStorage.getItem(FLAG) === "1";
  } catch {
    return false;
  }
}

export function demoWelcomeSeen() {
  if (welcomeSeen) return true;
  try {
    return sessionStorage.getItem(WELCOME) === "1";
  } catch {
    return false;
  }
}

export function markDemoWelcomeSeen() {
  welcomeSeen = true;
  try {
    sessionStorage.setItem(WELCOME, "1");
  } catch {
    /* storage can be unavailable in private modes */
  }
}

export function beginDemo() {
  active = true;
  welcomeSeen = false;
  try {
    sessionStorage.setItem(FLAG, "1");
    sessionStorage.removeItem(WELCOME);
  } catch {
    /* ignore */
  }
  imageCache.clear();
  store = createStore();
}

export function endDemo() {
  active = false;
  welcomeSeen = false;
  try {
    sessionStorage.removeItem(FLAG);
    sessionStorage.removeItem(WELCOME);
  } catch {
    /* ignore */
  }
  imageCache.clear();
  store = null;
}

export function getDemoUser() {
  return publicUser(getStore().user);
}

/* --------------------------------------------------------------------- seed */

const DAY = 86_400_000;
const HOUR = 3_600_000;

function createStore() {
  const now = Date.now();
  const stamp = (ms) => new Date(ms).toISOString();
  const ago = (ms) => stamp(now - ms);
  const days = (n) => ago(n * DAY);
  const hoursAgo = (n) => ago(n * HOUR);

  const user = {
    id: "demo-user",
    email: "demo@v2i.studio",
    full_name: "Demo Explorer",
    is_active: true,
    is_email_verified: true,
    profile_photo: null,
    upload_limit_mb: 2048,
    role: { id: "role-user", name: "user" },
    last_login_at: hoursAgo(0),
    created_at: days(21),
    updated_at: hoursAgo(0),
  };

  const projects = [
    {
      id: "proj-aurora",
      owner_id: user.id,
      name: "Aurora Headphones",
      description: "Noise-cancelling wireless headphones for the winter launch.",
      created_at: days(18),
      updated_at: days(2),
    },
    {
      id: "proj-nimbus",
      owner_id: user.id,
      name: "Nimbus Smartwatch",
      description: "A fitness-first smartwatch campaign for the new year.",
      created_at: days(9),
      updated_at: hoursAgo(1),
    },
    {
      id: "proj-terra",
      owner_id: user.id,
      name: "Terra Speaker",
      description: "Rugged outdoor speaker built for spring getaways.",
      created_at: days(4),
      updated_at: days(3),
    },
  ];

  const videos = [
    {
      id: "vid-aurora-hero",
      project_id: "proj-aurora",
      original_name: "aurora-headphones-hero.mp4",
      mime_type: "video/mp4",
      size_bytes: 18_400_000,
      duration_seconds: 12.6,
      width: 1280,
      height: 720,
      fps: 30,
      status: "completed",
      progress_percentage: 100,
      error_message: null,
      created_at: days(17),
      updated_at: days(17),
    },
    {
      id: "vid-aurora-close",
      project_id: "proj-aurora",
      original_name: "aurora-headphones-closeup.mp4",
      mime_type: "video/mp4",
      size_bytes: 11_200_000,
      duration_seconds: 8.2,
      width: 1280,
      height: 720,
      fps: 30,
      status: "completed",
      progress_percentage: 100,
      error_message: null,
      created_at: days(11),
      updated_at: days(11),
    },
    {
      id: "vid-nimbus-hero",
      project_id: "proj-nimbus",
      original_name: "nimbus-smartwatch-reveal.mp4",
      mime_type: "video/mp4",
      size_bytes: 22_800_000,
      duration_seconds: 15.4,
      width: 1920,
      height: 1080,
      fps: 30,
      status: "completed",
      progress_percentage: 100,
      error_message: null,
      created_at: days(8),
      updated_at: days(8),
    },
    {
      id: "vid-nimbus-live",
      project_id: "proj-nimbus",
      original_name: "nimbus-strap-colours.mp4",
      mime_type: "video/mp4",
      size_bytes: 15_900_000,
      duration_seconds: 10.2,
      width: 1280,
      height: 720,
      fps: 30,
      status: "processing",
      progress_percentage: 42,
      error_message: null,
      created_at: ago(25_000),
      updated_at: ago(25_000),
      _startedAt: now - 25_000,
      _duration: 60_000,
    },
    {
      id: "vid-terra-reel",
      project_id: "proj-terra",
      original_name: "terra-speaker-demo.mp4",
      mime_type: "video/mp4",
      size_bytes: 9_800_000,
      duration_seconds: 7.4,
      width: 1280,
      height: 720,
      fps: 30,
      status: "failed",
      progress_percentage: 100,
      error_message:
        "Frame extraction could not find a clear product region. Try a steadier clip.",
      created_at: days(3),
      updated_at: days(3),
    },
  ];

  const generation = (id, videoId, opts) => ({
    id,
    video_id: videoId,
    primary_color: opts.primary,
    secondary_color: opts.secondary,
    launch_date: opts.launch,
    contact_email: opts.email,
    mobile_number: opts.mobile,
    status: opts.status,
    progress_percentage: opts.progress ?? (opts.status === "completed" ? 100 : 0),
    error_message: opts.error ?? null,
    metadata_json: {
      heading: opts.heading ?? null,
      subheading: opts.subheading ?? null,
      stage:
        opts.stage ||
        (opts.status === "completed"
          ? "completed"
          : opts.status === "failed"
            ? "failed"
            : "generating"),
    },
    created_at: opts.created,
    updated_at: opts.created,
    ...(opts.startedAt ? { _startedAt: opts.startedAt, _duration: opts.duration } : {}),
  });

  const aurora = {
    email: "hello@aurorasound.com",
    mobile: "+91 98765 43210",
  };
  const nimbus = {
    email: "team@nimbus.fit",
    mobile: "+91 91234 56780",
  };
  const terra = {
    email: "studio@terrasound.in",
    mobile: "+91 99887 66554",
  };

  const generations = [
    generation("gen-aurora-hero", "vid-aurora-hero", {
      ...aurora,
      primary: "#403734",
      secondary: "#FE8A01",
      launch: "2027-01-15",
      heading: "Hear It Loud",
      subheading: "Drops Soon",
      status: "completed",
      created: days(15),
    }),
    generation("gen-aurora-navy", "vid-aurora-close", {
      ...aurora,
      primary: "#153A62",
      secondary: "#A9D6E5",
      launch: "2027-02-01",
      heading: "Sound, Reimagined",
      subheading: "Coming Soon",
      status: "completed",
      created: days(10),
    }),
    generation("gen-aurora-crimson", "vid-aurora-hero", {
      ...aurora,
      primary: "#B3261E",
      secondary: "#FFD39A",
      launch: "2027-03-08",
      heading: "Launch Day",
      subheading: "Save The Date",
      status: "completed",
      created: days(5),
    }),
    generation("gen-nimbus-green", "vid-nimbus-hero", {
      ...nimbus,
      primary: "#0B3D2E",
      secondary: "#FFC107",
      launch: "2027-01-25",
      heading: "Time To Move",
      subheading: "Wear The Future",
      status: "completed",
      created: days(7),
    }),
    generation("gen-nimbus-live", "vid-nimbus-hero", {
      ...nimbus,
      primary: "#2F5F9E",
      secondary: "#BFE3FF",
      launch: "2027-02-14",
      heading: "Built For More",
      subheading: "Almost Here",
      status: "processing",
      progress: 35,
      startedAt: now - 12_000,
      duration: 45_000,
      created: ago(12_000),
    }),
    generation("gen-terra-fail", "vid-terra-reel", {
      ...terra,
      primary: "#7A6660",
      secondary: "#FFD39A",
      launch: "2027-04-02",
      heading: "Made For Outside",
      subheading: "Spring 2027",
      status: "failed",
      error:
        "Teaser generation could not start because the source video failed processing.",
      created: days(3),
    }),
  ];

  const frames = {};
  const products = {};
  for (const video of videos) {
    if (video.status === "completed") {
      frames[video.id] = buildFrames(video);
      products[video.id] = buildProduct(video);
    }
  }

  const images = [];
  for (const item of generations) {
    if (item.status === "completed") images.push(buildImage(item, item.created_at));
  }

  const jobs = [];
  for (const video of videos) {
    jobs.push(buildJob("video_processing", "video", video));
  }
  for (const item of generations) {
    jobs.push(buildJob("teaser_generation", "generation", item));
  }
  jobs.sort((a, b) => new Date(b.created_at) - new Date(a.created_at));

  return {
    user,
    projects,
    videos,
    frames,
    products,
    generations,
    images,
    jobs,
    avatar: null,
    photoSeq: 0,
  };
}

function buildFrames(video) {
  const selected = 5;
  const created = video.created_at;
  return Array.from({ length: 12 }, (_, index) => {
    const quality = Math.min(0.99, 0.32 + index * 0.055 + (index === selected ? 0.09 : 0));
    return {
      id: `frame-${video.id}-${index}`,
      frame_index: index,
      timestamp_seconds: Number((index * ((video.duration_seconds || 12) / 12)).toFixed(2)),
      sharpness_score: Number((0.7 + (index % 4) * 0.06).toFixed(3)),
      brightness_score: Number((0.55 + (index % 3) * 0.08).toFixed(3)),
      clarity_score: Number((0.62 + (index % 5) * 0.05).toFixed(3)),
      product_visibility_score: Number((0.6 + (index % 6) * 0.05).toFixed(3)),
      quality_score: Number(quality.toFixed(3)),
      selected: index === selected,
      created_at: created,
    };
  });
}

function buildProduct(video) {
  return {
    id: `product-${video.id}`,
    mime_type: "image/png",
    width: 620,
    height: 610,
    confidence: 0.94,
    isolation_method: "background-removal",
    error_message: null,
    created_at: video.created_at,
  };
}

function buildImage(generation, createdAt) {
  return {
    id: `img-${generation.id}`,
    image_type: "teaser",
    mime_type: "image/png",
    width: 1080,
    height: 1350,
    size_bytes: 420_000,
    metadata_json: { template: "minimal-launch-teaser-v2" },
    created_at: createdAt,
    generation_id: generation.id,
  };
}

function buildJob(taskType, resourceType, resource) {
  const failed = resource.status === "failed";
  const completed = resource.status === "completed";
  const running = resource.status === "processing" || resource.status === "queued";
  return {
    id: `job-${taskType === "video_processing" ? "video" : "gen"}-${resource.id}`,
    task_id: `demo-task-${resource.id}`,
    task_type: taskType,
    status: failed ? "failed" : completed ? "completed" : running ? "running" : "queued",
    progress_percentage: resource.progress_percentage ?? 0,
    resource_type: resourceType,
    resource_id: resource.id,
    error_message: resource.error_message || null,
    started_at: running || completed || failed ? resource.created_at : null,
    completed_at: completed || failed ? resource.updated_at || resource.created_at : null,
    created_at: resource.created_at,
  };
}

/* ------------------------------------------------------------------ helpers */

function getStore() {
  if (!store) store = createStore();
  return store;
}

function nowISO() {
  return new Date().toISOString();
}

let idCounter = 0;
function nextId(prefix) {
  idCounter += 1;
  return `${prefix}-${Date.now().toString(36)}-${idCounter}`;
}

const publicUser = (user) => ({
  ...user,
  role: { ...user.role },
});

const publicProject = (project) => ({ ...project });

const publicVideo = (video) =>
  Object.fromEntries(Object.entries(video).filter(([key]) => !key.startsWith("_")));

const publicGeneration = (generation) =>
  Object.fromEntries(Object.entries(generation).filter(([key]) => !key.startsWith("_")));

const publicJob = (job) => ({ ...job });

const publicImage = (image) =>
  Object.fromEntries(Object.entries(image).filter(([key]) => key !== "generation_id"));

const newestFirst = (a, b) => new Date(b.created_at) - new Date(a.created_at);

/* --------------------------------------------------------------- simulation */

// Advance any queued/processing item based on elapsed real time. Reads call
// this so every page's existing polling shows live progress for free.
function tick() {
  const data = getStore();
  const now = Date.now();

  for (const video of data.videos) {
    if (video._startedAt == null) continue;
    const progress = Math.min(
      100,
      Math.max(0, Math.floor(((now - video._startedAt) / video._duration) * 100)),
    );
    video.progress_percentage = progress;
    video.updated_at = new Date(now).toISOString();
    video.status = progress >= 100 ? "completed" : progress < 6 ? "queued" : "processing";

    const job = data.jobs.find(
      (candidate) =>
        candidate.resource_type === "video" && candidate.resource_id === video.id,
    );
    if (job) {
      job.progress_percentage = progress;
      job.status = video.status === "completed" ? "completed" : "running";
      if (progress >= 100) job.completed_at = video.updated_at;
    }

    if (progress >= 100) {
      if (!data.frames[video.id]) data.frames[video.id] = buildFrames(video);
      if (!data.products[video.id]) data.products[video.id] = buildProduct(video);
      if (!video.width) {
        video.width = 1280;
        video.height = 720;
        video.fps = 30;
      }
      delete video._startedAt;
      delete video._duration;
    }
  }

  for (const generation of data.generations) {
    if (generation._startedAt == null) continue;
    const progress = Math.min(
      100,
      Math.max(
        0,
        Math.floor(((now - generation._startedAt) / generation._duration) * 100),
      ),
    );
    generation.progress_percentage = progress;
    generation.status = progress >= 100 ? "completed" : progress < 6 ? "queued" : "processing";
    generation.updated_at = new Date(now).toISOString();
    generation.metadata_json = {
      ...generation.metadata_json,
      stage:
        progress >= 100
          ? "completed"
          : progress < 30
            ? "composing artwork"
            : progress < 70
              ? "placing product"
              : "rendering image",
    };

    const job = data.jobs.find(
      (candidate) =>
        candidate.resource_type === "generation" &&
        candidate.resource_id === generation.id,
    );
    if (job) {
      job.progress_percentage = progress;
      job.status = progress >= 100 ? "completed" : "running";
      if (progress >= 100) job.completed_at = generation.updated_at;
    }

    if (progress >= 100) {
      if (!data.images.some((image) => image.generation_id === generation.id)) {
        data.images.push(buildImage(generation, generation.updated_at));
      }
      delete generation._startedAt;
      delete generation._duration;
    }
  }
}

/* ------------------------------------------------------------------ artwork */

const imageCache = new Map();

function canvasFont(weight, size, italic = false) {
  return `${italic ? "italic " : ""}${weight} ${size}px Inter, "Segoe UI", Arial, sans-serif`;
}

function fitText(ctx, text, maxWidth, startSize, minSize, weight = "900", italic = false) {
  let size = startSize;
  while (size > minSize) {
    ctx.font = canvasFont(weight, size, italic);
    if (ctx.measureText(text).width <= maxWidth) break;
    size -= 2;
  }
  ctx.font = canvasFont(weight, size, italic);
  return size;
}

function roundRect(ctx, x, y, width, height, radius) {
  const r = Math.min(radius, width / 2, height / 2);
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.lineTo(x + width - r, y);
  ctx.quadraticCurveTo(x + width, y, x + width, y + r);
  ctx.lineTo(x + width, y + height - r);
  ctx.quadraticCurveTo(x + width, y + height, x + width - r, y + height);
  ctx.lineTo(x + r, y + height);
  ctx.quadraticCurveTo(x, y + height, x, y + height - r);
  ctx.lineTo(x, y + r);
  ctx.quadraticCurveTo(x, y, x + r, y);
  ctx.closePath();
}

function drawCentreText(ctx, text, y, color, withShadow = true) {
  ctx.textAlign = "center";
  ctx.textBaseline = "top";
  ctx.fillStyle = color;
  if (withShadow) {
    ctx.shadowColor = "rgba(0,0,0,0.4)";
    ctx.shadowBlur = 14;
    ctx.shadowOffsetY = 6;
  }
  ctx.fillText(text, 540, y);
  ctx.shadowColor = "transparent";
  ctx.shadowBlur = 0;
  ctx.shadowOffsetY = 0;
}

function drawProduct(ctx, variant, cx, cy) {
  ctx.save();
  const shadow = ctx.createRadialGradient(cx, cy + 210, 20, cx, cy + 210, 250);
  shadow.addColorStop(0, "rgba(0,0,0,0.42)");
  shadow.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = shadow;
  ctx.beginPath();
  ctx.ellipse(cx, cy + 208, 250, 58, 0, 0, Math.PI * 2);
  ctx.fill();

  const metal = ctx.createLinearGradient(cx - 210, cy - 230, cx + 210, cy + 230);
  metal.addColorStop(0, "#FFFFFF");
  metal.addColorStop(0.42, "#EDE9E1");
  metal.addColorStop(1, "#BDB6AB");

  ctx.strokeStyle = "rgba(0,0,0,0.15)";
  ctx.lineWidth = 3;

  if (variant === 1) {
    // smartwatch
    ctx.fillStyle = metal;
    roundRect(ctx, cx - 98, cy - 248, 196, 496, 58);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = "#23272E";
    roundRect(ctx, cx - 152, cy - 132, 304, 304, 74);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = "#0B141A";
    roundRect(ctx, cx - 118, cy - 98, 236, 236, 52);
    ctx.fill();
    ctx.strokeStyle = "rgba(255,255,255,0.14)";
    ctx.lineWidth = 4;
    roundRect(ctx, cx - 104, cy - 84, 208, 208, 44);
    ctx.stroke();
    ctx.fillStyle = "#F7FAFC";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = canvasFont("700", 62);
    ctx.fillText("10:09", cx, cy - 8);
    ctx.fillStyle = "rgba(255,255,255,0.55)";
    ctx.font = canvasFont("600", 22);
    ctx.fillText("MOVE", cx, cy + 58);
  } else if (variant === 2) {
    // portable speaker
    ctx.fillStyle = metal;
    roundRect(ctx, cx - 176, cy - 205, 352, 420, 76);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = "rgba(20,24,30,0.82)";
    roundRect(ctx, cx - 146, cy - 165, 292, 340, 58);
    ctx.fill();
    ctx.fillStyle = "rgba(255,255,255,0.16)";
    for (let row = 0; row < 7; row += 1) {
      for (let col = 0; col < 5; col += 1) {
        ctx.beginPath();
        ctx.arc(cx - 96 + col * 48, cy - 118 + row * 44, 7, 0, Math.PI * 2);
        ctx.fill();
      }
    }
    ctx.fillStyle = metal;
    roundRect(ctx, cx - 64, cy + 138, 128, 22, 11);
    ctx.fill();
  } else {
    // headphones
    ctx.strokeStyle = metal;
    ctx.lineWidth = 48;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.arc(cx, cy - 20, 168, Math.PI * 1.03, Math.PI * 1.97);
    ctx.stroke();
    ctx.strokeStyle = "rgba(0,0,0,0.14)";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(cx, cy - 20, 192, Math.PI * 1.03, Math.PI * 1.97);
    ctx.stroke();

    ctx.fillStyle = metal;
    roundRect(ctx, cx - 232, cy + 6, 118, 198, 54);
    ctx.fill();
    ctx.stroke();
    roundRect(ctx, cx + 114, cy + 6, 118, 198, 54);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = "#2A2724";
    roundRect(ctx, cx - 212, cy + 32, 78, 146, 38);
    ctx.fill();
    roundRect(ctx, cx + 134, cy + 32, 78, 146, 38);
    ctx.fill();
  }

  ctx.restore();
}

function drawDateBadge(ctx, generation) {
  const width = 372;
  const height = 176;
  const header = 58;
  const left = (1080 - width) / 2;
  const top = 1030;
  const primary = isHex(generation.primary_color) ? generation.primary_color : "#403734";
  const secondary = isHex(generation.secondary_color) ? generation.secondary_color : "#FE8A01";
  const badge = mix(secondary, 0.25);
  const accent = mix(secondary, 0.48);

  ctx.save();
  ctx.shadowColor = "rgba(0,0,0,0.45)";
  ctx.shadowBlur = 24;
  const body = ctx.createLinearGradient(0, top, 0, top + height);
  body.addColorStop(0, mix(badge, 0.3));
  body.addColorStop(1, badge);
  ctx.fillStyle = body;
  roundRect(ctx, left, top, width, height, 26);
  ctx.fill();
  ctx.shadowColor = "transparent";

  // dark header band
  ctx.save();
  roundRect(ctx, left, top, width, height, 26);
  ctx.clip();
  ctx.fillStyle = shade(primary, 0.42);
  ctx.fillRect(left, top, width, header);
  ctx.restore();

  ctx.strokeStyle = accent;
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(left, top + header);
  ctx.lineTo(left + width, top + header);
  ctx.stroke();

  ctx.fillStyle = mix(accent, 0.35);
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.font = canvasFont("600", 22);
  const label = "LAUNCH DATE";
  const gap = 4;
  const chars = [...label];
  const labelWidth =
    chars.reduce((sum, char) => sum + ctx.measureText(char).width, 0) +
    gap * (chars.length - 1);
  let x = left + (width - labelWidth) / 2;
  ctx.textAlign = "left";
  for (const char of chars) {
    ctx.fillText(char, x, top + header / 2 + 1);
    x += ctx.measureText(char).width + gap;
  }

  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  const dateText = badgeDate(generation.launch_date);
  ctx.fillStyle = inkOn(badge);
  fitText(ctx, dateText, width - 48, 50, 26, "900");
  ctx.fillText(dateText, left + width / 2, top + header + (height - header) / 2 + 2);
  ctx.restore();
}

function renderTeaser(generation) {
  return new Promise((resolve, reject) => {
    try {
      const canvas = document.createElement("canvas");
      canvas.width = 1080;
      canvas.height = 1350;
      const ctx = canvas.getContext("2d");
      if (!ctx) throw new Error("Canvas is not available in this browser.");

      const primary = isHex(generation.primary_color)
        ? generation.primary_color
        : "#403734";
      const secondary = isHex(generation.secondary_color)
        ? generation.secondary_color
        : "#FE8A01";
      const glow = mix(secondary, 0.25);
      const accent = mix(secondary, 0.48);
      const textColor = inkOn(primary);

      const background = ctx.createRadialGradient(540, 702, 60, 540, 702, 780);
      background.addColorStop(0, glow);
      background.addColorStop(0.68, primary);
      background.addColorStop(1, shade(primary, 0.9));
      ctx.fillStyle = background;
      ctx.fillRect(0, 0, 1080, 1350);

      // faint decorative rings, matching the product artwork
      ctx.strokeStyle = `rgba(255,255,255,0.10)`;
      ctx.lineWidth = 2;
      [
        [540, 702, 372],
        [95, 455, 150],
        [985, 300, 95],
        [930, 760, 52],
        [140, 880, 34],
        [80, 1085, 88],
        [255, 1010, 18],
        [915, 440, 16],
      ].forEach(([x, y, r]) => {
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.stroke();
      });

      const video = store?.videos.find((item) => item.id === generation.video_id);
      const project = store?.projects.find((item) => item.id === video?.project_id);
      const projectName = (project?.name || "").toLowerCase();
      const variant = projectName.includes("watch")
        ? 1
        : projectName.includes("speaker")
          ? 2
          : 0;
      drawProduct(ctx, variant, 540, 702);

      const heading = (generation.metadata_json?.heading || "Something New").trim();
      const subheading = (generation.metadata_json?.subheading || "Is Coming").trim();

      const headingSize = fitText(ctx, heading, 907, 104, 34, "900");
      drawCentreText(ctx, heading, 96, textColor);
      const subSize = fitText(ctx, subheading, 648, 78, 26, "900", true);
      const subTop = 96 + headingSize + 26;
      drawCentreText(ctx, subheading, subTop, accent);

      ctx.strokeStyle = `rgba(255,255,255,0.35)`;
      ctx.lineWidth = 2;
      const lineY = subTop + subSize / 2;
      ctx.beginPath();
      ctx.moveTo(540 - 330, lineY);
      ctx.lineTo(540 - 200, lineY);
      ctx.moveTo(540 + 200, lineY);
      ctx.lineTo(540 + 330, lineY);
      ctx.stroke();

      drawDateBadge(ctx, generation);

      const contact = `${generation.contact_email}   |   ${generation.mobile_number}`;
      fitText(ctx, contact, 900, 28, 18, "500");
      ctx.globalAlpha = 0.92;
      drawCentreText(ctx, contact, 1262, textColor, false);
      ctx.globalAlpha = 1;

      canvas.toBlob(
        (blob) =>
          blob
            ? resolve(blob)
            : reject(new Error("Could not prepare the teaser image.")),
        "image/png",
      );
    } catch (error) {
      reject(error);
    }
  });
}

function teaserBlob(generation) {
  const key = [
    generation.id,
    generation.primary_color,
    generation.secondary_color,
    generation.launch_date,
    generation.metadata_json?.heading || "",
    generation.metadata_json?.subheading || "",
  ].join("|");
  if (!imageCache.has(key)) imageCache.set(key, renderTeaser(generation));
  return imageCache.get(key);
}

/* ------------------------------------------------------------------ routing */

const wait = () => new Promise((resolve) => setTimeout(resolve, 120 + Math.random() * 160));

function findVideo(id) {
  const video = getStore().videos.find((item) => item.id === id);
  if (!video) throw new DemoError(404, "Video not found");
  return video;
}

function findGeneration(id) {
  const generation = getStore().generations.find((item) => item.id === id);
  if (!generation) throw new DemoError(404, "Generation not found");
  return generation;
}

function findProject(id) {
  const project = getStore().projects.find((item) => item.id === id);
  if (!project) throw new DemoError(404, "Project not found");
  return project;
}

function removeJob(resourceType, resourceId) {
  const data = getStore();
  data.jobs = data.jobs.filter(
    (job) => !(job.resource_type === resourceType && job.resource_id === resourceId),
  );
}

function removeGeneration(id) {
  const data = getStore();
  data.generations = data.generations.filter((item) => item.id !== id);
  data.images = data.images.filter((item) => item.generation_id !== id);
  removeJob("generation", id);
}

function removeVideo(id) {
  const data = getStore();
  data.videos = data.videos.filter((item) => item.id !== id);
  delete data.frames[id];
  delete data.products[id];
  data.generations
    .filter((item) => item.video_id === id)
    .forEach((item) => removeGeneration(item.id));
  removeJob("video", id);
}

function parseGenerationBody(body) {
  return {
    primary_color: String(body.primary_color || "").toUpperCase(),
    secondary_color: String(body.secondary_color || "").toUpperCase(),
    launch_date: body.launch_date,
    contact_email: body.contact_email,
    mobile_number: body.mobile_number,
    metadata_json: {
      heading: body.heading || null,
      subheading: body.subheading || null,
      stage: "generating",
    },
  };
}

export async function demoRequest(path, { method = "GET", json, form, blob = false } = {}) {
  await wait();
  tick();
  const data = getStore();

  if (path === "/users/me") {
    if (method === "PUT") {
      const name = String(json?.full_name || "").trim();
      if (name.length < 2) throw new DemoError(422, "Enter your full name.");
      data.user.full_name = name;
      data.user.updated_at = nowISO();
    }
    return publicUser(data.user);
  }

  if (path === "/users/me/photo") {
    if (method === "POST") {
      const file = form?.get("photo");
      data.avatar = file || data.avatar;
      data.photoSeq += 1;
      data.user.profile_photo = `${data.user.id}/photo-${data.photoSeq}`;
      data.user.updated_at = nowISO();
      return publicUser(data.user);
    }
    if (method === "DELETE") {
      data.avatar = null;
      data.user.profile_photo = null;
      data.user.updated_at = nowISO();
      return publicUser(data.user);
    }
    if (!data.avatar) throw new DemoError(404, "No profile photo");
    return blob ? data.avatar : publicUser(data.user);
  }

  if (path === "/projects") {
    if (method === "POST") {
      const name = String(json?.name || "").trim();
      if (!name) throw new DemoError(422, "Name must not be blank");
      const project = {
        id: nextId("proj"),
        owner_id: data.user.id,
        name,
        description: json?.description || null,
        created_at: nowISO(),
        updated_at: nowISO(),
      };
      data.projects.unshift(project);
      return publicProject(project);
    }
    return [...data.projects].sort(newestFirst).map(publicProject);
  }

  let match = /^\/projects\/([^/]+)$/.exec(path);
  if (match) {
    const id = decodeURIComponent(match[1]);
    if (method === "DELETE") {
      findProject(id);
      data.projects = data.projects.filter((item) => item.id !== id);
      data.videos
        .filter((item) => item.project_id === id)
        .forEach((item) => removeVideo(item.id));
      return null;
    }
    return publicProject(findProject(id));
  }

  if (path === "/videos/upload") {
    if (method !== "POST") throw new DemoError(405, "Method not allowed");
    const projectId = String(form?.get("project_id") || "");
    findProject(projectId);
    const file = form?.get("file");
    const name = file?.name || "upload.mp4";
    const started = Date.now();
    const video = {
      id: nextId("vid"),
      project_id: projectId,
      original_name: name,
      mime_type: file?.type || "video/mp4",
      size_bytes: file?.size || 8_400_000,
      duration_seconds: null,
      width: null,
      height: null,
      fps: null,
      status: "queued",
      progress_percentage: 0,
      error_message: null,
      created_at: new Date(started).toISOString(),
      updated_at: new Date(started).toISOString(),
      _startedAt: started,
      _duration: 14_000,
    };
    data.videos.unshift(video);
    data.jobs.unshift(buildJob("video_processing", "video", video));
    return publicVideo(video);
  }

  match = /^\/videos\/([^/]+)\/file$/.exec(path);
  if (match) {
    const video = findVideo(decodeURIComponent(match[1]));
    if (!blob) throw new DemoError(400, "Expected a blob request");
    const project = data.projects.find((item) => item.id === video.project_id);
    const projectName = (project?.name || "").toLowerCase();
    const asset = projectName.includes("watch")
      ? "nimbus-reveal.mp4"
      : projectName.includes("speaker")
        ? "terra-demo.mp4"
        : "aurora-launch.mp4";
    let response;
    try {
      response = await fetch(`${DEMO_BASE}demo/${asset}`);
    } catch {
      throw new DemoError(404, "The demo video could not be loaded.");
    }
    if (!response.ok) throw new DemoError(404, "The demo video could not be loaded.");
    return response.blob();
  }

  match = /^\/videos\/([^/]+)\/frames$/.exec(path);
  if (match) {
    const id = decodeURIComponent(match[1]);
    findVideo(id);
    return (data.frames[id] || []).map((frame) => ({ ...frame }));
  }

  match = /^\/videos\/([^/]+)\/product$/.exec(path);
  if (match) {
    const id = decodeURIComponent(match[1]);
    findVideo(id);
    const product = data.products[id];
    if (!product) throw new DemoError(404, "Product not found");
    return { ...product };
  }

  match = /^\/videos\/([^/]+)\/generations$/.exec(path);
  if (match) {
    const videoId = decodeURIComponent(match[1]);
    findVideo(videoId);
    if (method !== "POST") throw new DemoError(405, "Method not allowed");
    const started = Date.now();
    const generation = {
      id: nextId("gen"),
      video_id: videoId,
      ...parseGenerationBody(json || {}),
      status: "queued",
      progress_percentage: 0,
      error_message: null,
      created_at: new Date(started).toISOString(),
      updated_at: new Date(started).toISOString(),
      _startedAt: started,
      _duration: 12_000,
    };
    data.generations.unshift(generation);
    data.jobs.unshift(buildJob("teaser_generation", "generation", generation));
    return publicGeneration(generation);
  }

  if (path === "/videos") {
    return [...data.videos].map(publicVideo);
  }

  match = /^\/videos\/([^/]+)$/.exec(path);
  if (match) {
    const id = decodeURIComponent(match[1]);
    if (method === "DELETE") {
      findVideo(id);
      removeVideo(id);
      return null;
    }
    return publicVideo(findVideo(id));
  }

  if (path === "/generations") {
    return [...data.generations].sort(newestFirst).map(publicGeneration);
  }

  match = /^\/generations\/([^/]+)\/images$/.exec(path);
  if (match) {
    const id = decodeURIComponent(match[1]);
    findGeneration(id);
    return data.images
      .filter((image) => image.generation_id === id)
      .map(publicImage);
  }

  match = /^\/generations\/([^/]+)$/.exec(path);
  if (match) {
    const id = decodeURIComponent(match[1]);
    if (method === "DELETE") {
      findGeneration(id);
      removeGeneration(id);
      return null;
    }
    return publicGeneration(findGeneration(id));
  }

  match = /^\/images\/([^/]+)\/download$/.exec(path);
  if (match) {
    const id = decodeURIComponent(match[1]);
    const image = data.images.find((item) => item.id === id);
    if (!image) throw new DemoError(404, "Image not found");
    const generation = findGeneration(image.generation_id);
    if (!blob) throw new DemoError(400, "Expected a blob request");
    return teaserBlob(generation);
  }

  if (path === "/jobs") {
    return [...data.jobs].sort(newestFirst).map(publicJob);
  }

  throw new DemoError(404, `This demo does not provide ${path}`);
}
