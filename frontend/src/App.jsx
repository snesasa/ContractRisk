import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import Layout from './layouts/Layout';
import WelcomePage from './pages/WelcomePage';
import ContractsHistoryPage from './pages/ContractsHistoryPage';
import AnalysisResultsPage from './pages/AnalysisResultsPage';

export default function App() {
  return (
    <Router>
      <Layout>
        <Routes>
          <Route path="/" element={<WelcomePage />} />
          <Route path="/history" element={<ContractsHistoryPage />} />
          <Route path="/contracts/:id" element={<AnalysisResultsPage />} />
        </Routes>
      </Layout>
    </Router>
  );
}
