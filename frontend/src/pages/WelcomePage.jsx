import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { checkHealth, uploadContract } from '../services/api';

export default function WelcomePage() {
  const [file, setFile] = useState(null);
  const [isDragging, setIsDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);
  const [backendStatus, setBackendStatus] = useState({ loading: true, healthy: false });
  const navigate = useNavigate();

  useEffect(() => {
    checkHealth()
      .then((data) => {
        if (data.status === 'ok' && data.database === 'connected') {
          setBackendStatus({ loading: false, healthy: true });
        } else {
          setBackendStatus({ loading: false, healthy: false });
        }
      })
      .catch(() => {
        setBackendStatus({ loading: false, healthy: false });
      });
  }, []);

  const handleFileChange = (e) => {
    const selectedFile = e.target.files[0];
    validateAndSetFile(selectedFile);
  };

  const validateAndSetFile = (selectedFile) => {
    setError(null);
    if (!selectedFile) return;

    if (selectedFile.type !== 'application/pdf' && !selectedFile.name.toLowerCase().endsWith('.pdf')) {
      setError('Please select a valid PDF contract document.');
      setFile(null);
      return;
    }

    // Limit to 25MB
    if (selectedFile.size > 25 * 1024 * 1024) {
      setError('File size exceeds the 25MB limit.');
      setFile(null);
      return;
    }

    setFile(selectedFile);
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => {
    setIsDragging(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      validateAndSetFile(e.dataTransfer.files[0]);
    }
  };

  const handleUploadAndAnalyze = async () => {
    if (!file) return;
    setUploading(true);
    setError(null);

    try {
      const data = await uploadContract(file);
      navigate(`/contracts/${data.id}`);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to upload contract. Please try again.');
      setUploading(false);
    }
  };

  const formatFileSize = (bytes) => {
    if (bytes < 1024) return bytes + ' bytes';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(2) + ' MB';
  };

  return (
    <div className="max-w-3xl mx-auto pt-6 pb-16">
      {/* Hero Header */}
      <div className="text-center mb-12">
        <h1 className="text-3xl sm:text-4xl font-serif font-bold text-[#0a192f] tracking-tight mb-4">
          Understand the risks in your contracts.
        </h1>
        <p className="text-base text-[#486581] max-w-xl mx-auto leading-relaxed">
          Upload a contract to identify risky clauses, understand their categories and explore potential issues with local AI analysis.
        </p>

        {/* Show warning only if backend is unreachable */}
        {!backendStatus.loading && !backendStatus.healthy && (
          <div className="mt-4 inline-flex items-center space-x-2 text-xs text-amber-700 bg-amber-50 px-3 py-1 rounded-full border border-amber-200">
            <span className="w-2 h-2 rounded-full bg-amber-500" />
            <span>System Offline — please start the backend server</span>
          </div>
        )}
      </div>

      {/* Upload Box */}
      <div className="bg-white border border-[#e5e7eb] rounded-lg p-8 shadow-sm">
        {!file ? (
          <div
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
            className={`border-2 border-dashed rounded-md p-10 text-center transition-all ${
              isDragging
                ? 'border-[#b8903c] bg-[#fbf9f1]'
                : 'border-[#cbd5e1] hover:border-[#9fb3c8] bg-[#fcfcfb]'
            }`}
          >
            <div className="w-12 h-12 mx-auto mb-4 rounded-full bg-[#f0f4f8] border border-[#d9e2ec] flex items-center justify-center text-[#486581]">
              <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
            </div>
            <p className="text-sm font-medium text-[#0a192f] mb-1">
              Drag and drop your PDF contract here
            </p>
            <p className="text-xs text-[#627d98] mb-5">
              Supports standard contractual agreements (PDF up to 25MB)
            </p>

            <label className="inline-flex items-center px-4 py-2 border border-[#b8903c] rounded text-sm font-medium text-[#7e5727] bg-[#fbf9f1] hover:bg-[#f5f0db] cursor-pointer transition-colors">
              <span>Choose PDF File</span>
              <input
                type="file"
                accept=".pdf,application/pdf"
                className="hidden"
                onChange={handleFileChange}
              />
            </label>
          </div>
        ) : (
          <div className="space-y-6">
            <div className="flex items-center justify-between p-4 bg-[#f8f9fa] border border-[#e5e7eb] rounded">
              <div className="flex items-center space-x-3 truncate">
                <div className="w-9 h-9 rounded bg-[#f0f4f8] text-[#486581] flex items-center justify-center flex-shrink-0">
                  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                  </svg>
                </div>
                <div className="truncate">
                  <p className="text-sm font-medium text-[#0a192f] truncate">{file.name}</p>
                  <p className="text-xs text-[#627d98]">{formatFileSize(file.size)}</p>
                </div>
              </div>

              <button
                type="button"
                onClick={() => setFile(null)}
                disabled={uploading}
                className="text-xs text-[#829ab1] hover:text-[#d14343] px-2 py-1 transition-colors"
              >
                Remove
              </button>
            </div>

            {error && (
              <div className="p-3 text-xs text-[#d14343] bg-red-50 border border-red-200 rounded">
                {error}
              </div>
            )}

            <div className="flex items-center justify-end space-x-3 pt-2">
              <button
                type="button"
                onClick={() => setFile(null)}
                disabled={uploading}
                className="px-4 py-2 border border-[#cbd5e1] rounded text-sm text-[#486581] hover:bg-[#f8f9fa] transition-colors"
              >
                Replace
              </button>
              <button
                type="button"
                onClick={handleUploadAndAnalyze}
                disabled={uploading || !backendStatus.healthy}
                className="px-5 py-2 bg-[#0a192f] text-white rounded text-sm font-medium hover:bg-[#102a43] disabled:opacity-50 transition-colors flex items-center space-x-2"
              >
                {uploading ? (
                  <>
                    <svg className="animate-spin -ml-1 mr-2 h-4 w-4 text-white" fill="none" viewBox="0 0 24 24">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                    </svg>
                    <span>Extracting Clauses...</span>
                  </>
                ) : (
                  <span>Analyze Contract</span>
                )}
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Trust & Architecture notes */}
      <div className="mt-12 grid grid-cols-1 sm:grid-cols-3 gap-6 text-left">
        <div className="p-4 border-l-2 border-[#b8903c] bg-white rounded-r border border-[#f1f3f5]">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-[#0a192f] mb-1">Fine-Tuned BERT</h4>
          <p className="text-xs text-[#627d98] leading-relaxed">
            Classifies contractual provisions across 41 verified categories from legal risk datasets.
          </p>
        </div>
        <div className="p-4 border-l-2 border-[#b8903c] bg-white rounded-r border border-[#f1f3f5]">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-[#0a192f] mb-1">Rule Risk Engine</h4>
          <p className="text-xs text-[#627d98] leading-relaxed">
            Transparent detection of ambiguous deadlines, unbounded liability, and vague obligations.
          </p>
        </div>
        <div className="p-4 border-l-2 border-[#b8903c] bg-white rounded-r border border-[#f1f3f5]">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-[#0a192f] mb-1">Local Qwen3 & RAG</h4>
          <p className="text-xs text-[#627d98] leading-relaxed">
            Grounded risk explanations and dispute scenarios powered by 9,447 similar dataset clauses.
          </p>
        </div>
      </div>
    </div>
  );
}
