import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { HomePage } from "@/pages/HomePage";

const JobPage = lazy(() => import("@/pages/JobPage").then((module) => ({ default: module.JobPage })));
const WikiPage = lazy(() => import("@/pages/WikiPage").then((module) => ({ default: module.WikiPage })));

export default function App() {
  return (
    <Suspense fallback={<main className="center-state">加载页面</main>}>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/jobs/:jobId" element={<JobPage />} />
        <Route path="/wiki/:repoId" element={<WikiPage />} />
        <Route path="/wiki/:repoId/:slug" element={<WikiPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  );
}
