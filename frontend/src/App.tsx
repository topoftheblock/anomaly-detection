import { Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { AnalyzeDocument } from "./pages/AnalyzeDocument";
import { Benchmark } from "./pages/Benchmark";
import { Dashboard } from "./pages/Dashboard";
import { DocumentDetail } from "./pages/DocumentDetail";
import { ReviewQueue } from "./pages/ReviewQueue";

function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="documents" element={<ReviewQueue />} />
        <Route path="documents/:id" element={<DocumentDetail />} />
        <Route path="analyze" element={<AnalyzeDocument />} />
        <Route path="benchmark" element={<Benchmark />} />
      </Route>
    </Routes>
  );
}

export default App;
