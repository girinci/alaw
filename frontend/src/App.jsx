import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout.jsx";
import { PassagePanelProvider } from "./components/PassagePanel.jsx";
import Home from "./pages/Home.jsx";
import NewCase from "./pages/NewCase.jsx";
import MyCases from "./pages/MyCases.jsx";
import CaseDetail from "./pages/CaseDetail.jsx";
import SummaryReview from "./pages/SummaryReview.jsx";
import Preparation from "./pages/Preparation.jsx";
import PackagePage from "./pages/PackagePage.jsx";
import RehearsalPage from "./pages/RehearsalPage.jsx";
import RehearsalReportPage from "./pages/RehearsalReportPage.jsx";

export default function App() {
  return (
    <PassagePanelProvider>
      <Layout>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/cases" element={<MyCases />} />
          <Route path="/cases/new" element={<NewCase />} />
          <Route path="/cases/:caseId" element={<CaseDetail />} />
          <Route path="/cases/:caseId/summary" element={<SummaryReview />} />
          <Route path="/cases/:caseId/prepare" element={<Preparation />} />
          <Route path="/cases/:caseId/package" element={<PackagePage />} />
          <Route path="/cases/:caseId/rehearsal" element={<RehearsalPage />} />
          <Route path="/rehearsal/:sessionId/report" element={<RehearsalReportPage />} />
        </Routes>
      </Layout>
    </PassagePanelProvider>
  );
}
