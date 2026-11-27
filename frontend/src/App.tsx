import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Layout } from "./components/Layout";
import { Spinner } from "./components/ui";
import { useAuth } from "./lib/hooks";
import { AuthPage } from "./pages/Auth";
import { Copilot } from "./pages/Copilot";
import { Dashboard } from "./pages/Dashboard";
import { Explore } from "./pages/Explore";
import { Insights } from "./pages/Insights";
import { ResumeLab } from "./pages/ResumeLab";
import { Settings } from "./pages/Settings";
import { SkillRadar } from "./pages/SkillRadar";
import { Tracker } from "./pages/Tracker";

function Protected() {
  const { user, ready } = useAuth();
  const loc = useLocation();
  if (!ready) return <div style={{ display: "grid", placeItems: "center", height: "100vh" }}><Spinner /></div>;
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname + loc.search }} />;
  return <Layout />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />
      <Route element={<Protected />}>
        <Route index element={<Dashboard />} />
        <Route path="resume" element={<ResumeLab />} />
        <Route path="jobs" element={<Explore />} />
        <Route path="tracker" element={<Tracker />} />
        <Route path="skills" element={<SkillRadar />} />
        <Route path="insights" element={<Insights />} />
        <Route path="copilot" element={<Copilot />} />
        <Route path="settings" element={<Settings />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
