import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useLanguage } from '../../i18n/useLanguage';
import './Scripts.module.css';

interface TestStep {
  id: number;
  description: string;
}

interface TestScenario {
  id: string;
  name: string;
  goal: string;
  steps: TestStep[];
  platform: string;
  status: string;
  createdAt: string;
  updatedAt: string;
}

interface ScenarioListResponse {
  code: number;
  msg: string;
  data: {
    scenarios: TestScenario[];
    total: number;
  };
}

const TestScripts: React.FC = () => {
  const { t } = useLanguage();
  const [scripts, setScripts] = useState<TestScenario[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchScripts();
  }, []);

  const fetchScripts = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await axios.get<ScenarioListResponse>('/api/scenarios');
      if (response.data.code === 200 && response.data.data) {
        setScripts(response.data.data.scenarios);
      } else {
        setError(response.data.msg);
      }
    } catch (err) {
      if (axios.isAxiosError(err)) {
        setError(err.response?.data?.msg || err.message);
      } else {
        setError('Failed to fetch scripts');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page-container">
      <div className="page-header">
        <h1>{t('scripts.title')}</h1>
      </div>

      {error && (
        <div className="error-message">
          {error}
          <button onClick={() => setError(null)}>×</button>
        </div>
      )}

      {loading ? (
        <div className="loading">Loading...</div>
      ) : scripts.length === 0 ? (
        <div className="empty-state">
          <p>{t('scripts.noScripts')}</p>
        </div>
      ) : (
        <table className="scripts-table">
          <thead>
            <tr>
              <th>{t('scripts.name')}</th>
              <th>{t('scripts.platform')}</th>
              <th>{t('scripts.status')}</th>
              <th>{t('scripts.steps')}</th>
              <th>{t('scripts.createdAt')}</th>
            </tr>
          </thead>
          <tbody>
            {scripts.map(script => (
              <tr key={script.id}>
                <td>{script.name}</td>
                <td>{script.platform}</td>
                <td>{script.status}</td>
                <td>{script.steps.length}</td>
                <td>{new Date(script.createdAt).toLocaleDateString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
};

export default TestScripts;
