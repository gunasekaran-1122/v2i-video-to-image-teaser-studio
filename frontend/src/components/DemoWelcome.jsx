import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { DEMO_SHOWCASE_ID, demoWelcomeSeen, markDemoWelcomeSeen } from "../demo.js";
import Modal from "./Modal.jsx";

// A one-time orientation card shown when the demo starts. It explains the real
// workflow and links to sample records so visitors know where to begin.
export default function DemoWelcome() {
  const [open, setOpen] = useState(() => !demoWelcomeSeen());
  const navigate = useNavigate();

  const close = () => {
    markDemoWelcomeSeen();
    setOpen(false);
  };

  const go = (path) => {
    close();
    navigate(path);
  };

  if (!open) return null;

  return (
    <Modal
      title="Welcome to the demo"
      onClose={close}
      footer={(
        <>
          <button type="button" className="btn o sm" onClick={() => go(`/teasers/${DEMO_SHOWCASE_ID}`)}>
            See a finished teaser
          </button>
          <button type="button" className="btn sm" onClick={() => go("/projects")}>
            Explore projects
          </button>
        </>
      )}
    >
      <p className="demo-welcome-lead">
        You are inside a fully interactive workspace with sample launches. Everything runs in
        this browser tab — no account is created and nothing is saved to the server.
      </p>
      <ol className="demo-welcome-steps">
        <li><b>Projects</b> group the videos for one product launch.</li>
        <li><b>Upload a clip</b> and watch frames and the product get picked automatically.</li>
        <li><b>Create a teaser</b> with your colours, launch date, heading and contact details.</li>
        <li><b>Preview and download</b> the finished 1080 × 1350 PNG.</li>
      </ol>
      <p className="demo-welcome-note">
        Tip: open a completed video to try the generator, or start from a ready teaser to see the
        result. You can leave the demo at any time from the bar at the top.
      </p>
    </Modal>
  );
}
