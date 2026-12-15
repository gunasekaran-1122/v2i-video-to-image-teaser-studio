import { Link, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth.jsx";
import Avatar from "./Avatar.jsx";
import Brand from "./Brand.jsx";
import DemoWelcome from "./DemoWelcome.jsx";

export default function Layout() {
  const { user, demo, logout } = useAuth();
  const link = ({ isActive }) => (isActive ? "on" : "");
  const isAdmin = user?.role?.name === "admin";

  return (
    <div className="app">
      <nav className="side" aria-label="Main">
        <Link to="/" className="side-brand" aria-label="V2I Teaser Studio dashboard">
          <Brand dark size={40} />
        </Link>
        <NavLink to="/" end className={link}>Dashboard</NavLink>
        <NavLink to="/projects" className={link}>Projects</NavLink>
        <NavLink to="/videos" className={link}>Videos</NavLink>
        <NavLink to="/teasers" className={link}>Teasers</NavLink>
        <NavLink to="/jobs" className={link}>Jobs</NavLink>
        {isAdmin && (
          <>
            <span className="side-section">Admin</span>
            <NavLink to="/admin/analytics" className={link}>Analytics</NavLink>
            <NavLink to="/admin/storage" className={link}>Storage</NavLink>
            <NavLink to="/admin/jobs" className={link}>Job monitor</NavLink>
            <NavLink to="/admin/users" className={link}>Users &amp; admins</NavLink>
          </>
        )}
      </nav>
      <div className="main">
        {demo && (
          <div className="demo-bar" role="status">
            <span className="demo-badge">Demo</span>
            <span className="demo-bar-copy">
              <b>Sample workspace.</b>
            </span>
            <div className="demo-bar-actions">
              <Link className="btn o sm" to="/projects">Browse projects</Link>
              <button type="button" className="btn sm" onClick={logout}>Exit demo</button>
            </div>
          </div>
        )}
        <div className="userbar">
          <Link className="user-chip" to="/profile" aria-label="Open your profile">
            <Avatar user={user} size={34} />
            <span className="user-chip-text">
              <b>{user.full_name}</b>
              <small>{demo ? "Demo explorer" : "View profile"}</small>
            </span>
          </Link>
          {!demo && <button className="btn o sm" onClick={logout}>Sign out</button>}
        </div>
        <Outlet />
      </div>
      {demo && <DemoWelcome />}
    </div>
  );
}
