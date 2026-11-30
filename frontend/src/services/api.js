import axios from 'axios';

const api = axios.create({
  baseURL: '/api',
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 60000,
});

export const checkHealth = async () => {
  const response = await api.get('/health');
  return response.data;
};

export const getContracts = async () => {
  const response = await api.get('/contracts');
  return response.data;
};

export const getContract = async (id) => {
  const response = await api.get(`/contracts/${id}`);
  return response.data;
};

export const uploadContract = async (file) => {
  const formData = new FormData();
  formData.append('file', file);
  const response = await api.post('/contracts/upload', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
};

export const analyzeContract = async (id) => {
  const response = await api.post(`/contracts/${id}/analyze`);
  return response.data;
};

export const getAnalysisStatus = async (id) => {
  const response = await api.get(`/contracts/${id}/status`);
  return response.data;
};

export const explainRisk = async (findingId) => {
  const response = await api.post(`/risks/${findingId}/explain`, null, {
    timeout: 180000,
  });
  return response.data;
};

export const deleteContract = async (id) => {
  const response = await api.delete(`/contracts/${id}`);
  return response.data;
};

export const getSimilarExamples = async (clauseId) => {
  const response = await api.get(`/clauses/${clauseId}/similar-examples`);
  return response.data;
};

export default api;
