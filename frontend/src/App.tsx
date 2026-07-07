import { Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { AnomalyDetail } from "./pages/AnomalyDetail";
import { AnomalyQueue } from "./pages/AnomalyQueue";
import { Dashboard } from "./pages/Dashboard";
import { DocumentUpload } from "./pages/DocumentUpload";

function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="anomalies" element={<AnomalyQueue />} />
        <Route path="documents/:id" element={<AnomalyDetail />} />
        <Route path="upload" element={<DocumentUpload />} />
      </Route>
    </Routes>
  );
}

export default App;
