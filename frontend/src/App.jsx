import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth.jsx";
import Layout from "./components/Layout.jsx";
import Login from "./pages/Login.jsx";
import Register from "./pages/Register.jsx";
import ForgotPassword from "./pages/ForgotPassword.jsx";
import ResetPassword from "./pages/ResetPassword.jsx";
import Profile from "./pages/Profile.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Projects from "./pages/Projects.jsx";
import ProjectDetail from "./pages/ProjectDetail.jsx";
import Videos from "./pages/Videos.jsx";
import VideoDetail from "./pages/VideoDetail.jsx";
import Teasers from "./pages/Teasers.jsx";
import GenerationView from "./pages/GenerationView.jsx";
import Jobs from "./pages/Jobs.jsx";
import AdminUsers from "./pages/AdminUsers.jsx";
import AdminStorage from "./pages/AdminStorage.jsx";
import AdminJobs from "./pages/AdminJobs.jsx";
import AdminAnalytics from "./pages/AdminAnalytics.jsx";
import RequireAdmin from "./components/RequireAdmin.jsx";
import LandingPage from "./pages/LandingPage.jsx";

export default function App() {
  const { user, ready } = useAuth();
  if (!ready) return <p className="center-note">Loading…</p>;
  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/" replace /> : <Login />} />
      <Route path="/register" element={user ? <Navigate to="/" replace /> : <Register />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/reset-password" element={<ResetPassword />} />
      <Route path="/" element={user ? <Layout /> : <LandingPage />}>
        <Route index element={<Dashboard />} />
      </Route>
      <Route element={user ? <Layout /> : <Navigate to="/login" replace />}>
        <Route path="/profile" element={<Profile />} />
        <Route path="/projects" element={<Projects />} />
        <Route path="/projects/:id" element={<ProjectDetail />} />
        <Route path="/videos" element={<Videos />} />
        <Route path="/videos/:id" element={<VideoDetail />} />
        <Route path="/teasers" element={<Teasers />} />
        <Route path="/teasers/:id" element={<GenerationView />} />
        <Route path="/jobs" element={<Jobs />} />
        <Route path="/admin/analytics" element={<RequireAdmin><AdminAnalytics /></RequireAdmin>} />
        <Route path="/admin/storage" element={<RequireAdmin><AdminStorage /></RequireAdmin>} />
        <Route path="/admin/jobs" element={<RequireAdmin><AdminJobs /></RequireAdmin>} />
        <Route path="/admin/users" element={<RequireAdmin><AdminUsers /></RequireAdmin>} />
      </Route>
      <Route path="*" element={<Navigate to={user ? "/" : "/login"} replace />} />
    </Routes>
  );
}
