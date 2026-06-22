import { useState, useEffect } from 'react';
import axios from 'axios';
import styles from './Home.module.css';
import { useLanguage } from '../../i18n/useLanguage';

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

function Home() {
  const { t } = useLanguage();
  const [testGoal, setTestGoal] = useState('');
  const [steps, setSteps] = useState<TestStep[]>([]);
  const [editingStepId, setEditingStepId] = useState<number | null>(null);
  const [editingStepDescription, setEditingStepDescription] = useState('');
  const [newStepDescription, setNewStepDescription] = useState('');
  const [stepCounter, setStepCounter] = useState(1);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [scenarios, setScenarios] = useState<TestScenario[]>([]);
  const [currentScenarioId, setCurrentScenarioId] = useState<string | null>(null);
  const [editorVisible, setEditorVisible] = useState(false);
  const [loadingScenarios, setLoadingScenarios] = useState(false);

  const handleAddStep = () => {
    if (newStepDescription.trim() !== '') {
      setSteps([...steps, { id: stepCounter, description: newStepDescription }]);
      setNewStepDescription('');
      setStepCounter(stepCounter + 1);
    }
  };

  const handleRemoveStep = (stepId: number) => {
    const updatedSteps = steps.filter(step => step.id !== stepId);
    setSteps(updatedSteps);
    if (editingStepId === stepId) {
      setEditingStepId(null);
      setEditingStepDescription('');
    }
  };

  const handleEditStep = (stepId: number, description: string) => {
    setEditingStepId(stepId);
    setEditingStepDescription(description);
  };

  const handleEditStepChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setEditingStepDescription(e.target.value);
  };

  const handleEditStepSave = (stepId: number) => {
    if (editingStepDescription.trim() === '') return;
    setSteps(steps.map(step => step.id === stepId ? { ...step, description: editingStepDescription } : step));
    setEditingStepId(null);
    setEditingStepDescription('');
  };

  const handleEditStepCancel = () => {
    setEditingStepId(null);
    setEditingStepDescription('');
  };

  const fetchScenarios = async () => {
    setLoadingScenarios(true);
    try {
      const response = await axios.get<ScenarioListResponse>('/api/scenarios');
      if (response.data.code === 200) {
        setScenarios(response.data.data.scenarios);
      }
    } catch (err) {
      console.error('Failed to fetch scenarios:', err);
    } finally {
      setLoadingScenarios(false);
    }
  };

  useEffect(() => {
    fetchScenarios();
  }, []);

  const saveScenario = async () => {
    if (!testGoal.trim() && steps.length === 0) return;

    try {
      const payload = {
        name: testGoal.trim(),
        goal: testGoal.trim(),
        steps: steps,
        platform: 'android',
        status: 'active',
        userId: ''
      };

      if (currentScenarioId) {
        await axios.put(`/api/scenarios/${currentScenarioId}`, payload);
      } else if (testGoal.trim() && steps.length > 0) {
        const response = await axios.post('/api/scenarios', payload);
        if (response.data.code === 200 && response.data.data) {
          setCurrentScenarioId(response.data.data.id);
        }
      }
      fetchScenarios();
      setError(null);
    } catch (err) {
      console.error('Failed to save scenario:', err);
      setError(t('home.errAutoSave'));
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => {
      saveScenario();
    }, 1000);
    return () => clearTimeout(timer);
  }, [testGoal, steps]);

  const handleLoadScenario = (scenario: TestScenario) => {
    setTestGoal(scenario.goal);
    setSteps([...scenario.steps]);
    setCurrentScenarioId(scenario.id);
    const maxStepId = scenario.steps.length > 0 ? Math.max(...scenario.steps.map(s => s.id)) : 0;
    setStepCounter(maxStepId + 1);
    setError(null);
    setEditorVisible(true);
  };

  const handleNewScenario = () => {
    setTestGoal('');
    setSteps([]);
    setCurrentScenarioId(null);
    setStepCounter(1);
    setError(null);
    setEditorVisible(true);
  };

  const handleDeleteScenario = async (scenarioId: string) => {
    try {
      await axios.delete(`/api/scenarios/${scenarioId}`);
      if (currentScenarioId === scenarioId) {
        handleNewScenario();
      }
      fetchScenarios();
      setError(null);
      setSuccess(t('home.scenarioRemoved'));
      setTimeout(() => setSuccess(null), 3000);
    } catch (err) {
      setError(t('home.errDelete'));
      setSuccess(null);
    }
  };

  const handleStopTest = async () => {
    try {
      await axios.post('/api/stop-test');
      setSuccess(t('home.testStopped'));
      setTimeout(() => setSuccess(null), 4000);
    } catch (err) {
      console.error('Failed to stop test:', err);
      setError(t('home.errUnexpected'));
    }
  };

  const handleRunTest = async () => {
    if (!testGoal.trim()) {
      setError(t('home.errGoal'));
      return;
    }

    if (steps.length === 0) {
      setError(t('home.errSteps'));
      return;
    }

    const packageName = localStorage.getItem('packageName')?.trim();
    if (!packageName) {
      setError(t('home.errPackageName'));
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const payload = {
        goal: testGoal,
        packageName,
        steps: steps.map(step => step.description),
      };

      const response = await axios.post('/api/run-test', payload, {
        headers: {
          'Content-Type': 'application/json',
        },
        timeout: 3 * 60_000,
        withCredentials: false,
      });

      console.log('Test execution response:', response.data);
      setSuccess(t('home.testSuccess'));
      setTimeout(() => setSuccess(null), 4000);
    } catch (err) {
      console.error('Test execution failed:', err);

      let errorMessage = t('home.errUnexpected');

      if (axios.isAxiosError(err)) {
        if (err.code === 'ECONNABORTED') {
          errorMessage = t('home.errTimeout');
        } else if (err.code === 'ERR_NETWORK') {
          errorMessage = t('home.errNetwork');
        } else if (err.response) {
          const responseData = err.response.data;
          const statusText = err.response.statusText;
          const status = err.response.status;

          if (responseData) {
            if (typeof responseData === 'string') {
              errorMessage = t('home.errServer', { status, message: responseData });
            } else if (responseData.message) {
              errorMessage = t('home.errServer', { status, message: responseData.message });
            } else if (responseData.error) {
              errorMessage = t('home.errServer', { status, message: responseData.error });
            } else {
              errorMessage = t('home.errServer', { status, message: JSON.stringify(responseData) });
            }
          } else {
            errorMessage = statusText || t('home.errServer', { status, message: '' });
          }
        } else if (err.request) {
          errorMessage = t('home.errNoResponse');
        } else {
          errorMessage = err.message || t('home.errFailedExecute');
        }
      } else {
        errorMessage = err instanceof Error ? err.message : String(err);
      }

      setError(errorMessage);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className={styles.container}>
      <h1>{t('home.title')}</h1>
      <div className={styles.mainLayout}>
        <div className={styles.leftPanel}>
          <div className={styles.panelTitle}>
            <span className="icon">📋</span>{t('home.testScenarios')}
          </div>

          <div className={styles.scenarioList}>
            {loadingScenarios ? (
              <div className={styles.emptyScenarios}>Loading...</div>
            ) : scenarios.length === 0 ? (
              <div className={styles.emptyScenarios}>
                <span className="icon">📝</span>
                <div>{t('home.noScenarios')}</div>
              </div>
            ) : (
              <>
                <h3>{t('home.savedScenarios', { count: scenarios.length })}</h3>
                {scenarios.map((scenario) => (
                  <div
                    key={scenario.id}
                    className={`${styles.scenarioItem} ${scenario.id === currentScenarioId ? styles.active : ''}`}
                    onClick={() => handleLoadScenario(scenario)}
                  >
                    <div className={styles.scenarioInfo}>
                      <div className={styles.scenarioTitle}>{scenario.name}</div>
                      <div className={styles.scenarioDetails}>
                        {t('home.stepsCount', { count: scenario.steps.length })}<br/>
                        {t('home.updated', { date: new Date(scenario.updatedAt).toLocaleDateString() })}
                      </div>
                    </div>
                    <div className={styles.scenarioActions}>
                      <button
                        className={`${styles.button} ${styles.btnSmall} ${styles.btnDanger}`}
                        onClick={(e) => {
                          e.stopPropagation();
                          handleDeleteScenario(scenario.id);
                        }}
                      >
                        🗑
                      </button>
                    </div>
                  </div>
                ))}
              </>
            )}
          </div>

          <div className={styles.scenarioControls}>
            <div className={styles.scenarioControlsRow}>
              <button
                className={`${styles.button} ${styles.btnSecondary}`}
                onClick={handleNewScenario}
              >{t('home.newScenario')}
              </button>
            </div>
          </div>
        </div>

        <div className={styles.rightPanel}>
          {!editorVisible && !currentScenarioId && !testGoal.trim() && steps.length === 0 ? (
            <div className={styles.welcomeState}>
              <div className={styles.welcomeIcon} aria-hidden="true">📱</div>
              <h2>{t('home.welcomeTitle')}</h2>
              <p>{t('home.welcomeBody')}</p>
              <button
                className={`${styles.button} ${styles.btnRunTest}`}
                onClick={handleNewScenario}
              >
                {t('home.welcomeCta')}
              </button>
            </div>
          ) : (
          <>
          <div className={styles.formSection}>
            <div className={styles.formSectionTitle}>
              <span className="icon">🎯</span>{t('home.testObjective')}
            </div>
            <div className={styles.formGroup}>
              <label htmlFor="test-goal">{t('home.testGoalLabel')}</label>
              <textarea
                id="test-goal"
                rows={2}
                placeholder={t('home.testGoalPlaceholder')}
                value={testGoal}
                onChange={(e) => setTestGoal(e.target.value)}
              ></textarea>
            </div>
          </div>

          <div className={styles.testStepsSection}>
            <div className={styles.formSectionTitle}>
              <span className="icon">⚡</span>{t('home.testStepsCount', { count: steps.length })}
            </div>

            <div className={styles.stepsContainer}>
              {steps.length === 0 ? (
                <div className={styles.emptyState}>{t('home.noSteps')}</div>
              ) : (
                steps.map((step, index) => (
                  <div key={step.id} className={styles.stepItem}>
                    <div style={{ display: 'flex', alignItems: 'center', width: '100%' }}>
                      <div className={styles.stepNumber}>{index + 1}</div>
                      {editingStepId === step.id ? (
                        <>
                          <input
                            type="text"
                            value={editingStepDescription}
                            onChange={handleEditStepChange}
                            className={styles.stepEditInput}
                            style={{ flex: 1, marginRight: '8px' }}
                          />
                          <button
                            className={`${styles.button} ${styles.btnSmall} ${styles.btnPrimary}`}
                            onClick={() => handleEditStepSave(step.id)}
                            style={{ marginRight: '4px' }}
                          >{t('home.save')}</button>
                          <button
                            className={`${styles.button} ${styles.btnSmall} ${styles.btnSecondary}`}
                            onClick={handleEditStepCancel}
                            style={{ marginRight: '4px' }}
                          >{t('home.cancel')}</button>
                        </>
                      ) : (
                        <>
                          <div className={styles.stepContent} style={{ flex: 1 }}>{step.description}</div>
                          <button
                            className={`${styles.button} ${styles.btnEdit}`}
                            onClick={() => handleEditStep(step.id, step.description)}
                            title={t('home.editStep')}
                          >
                            <span className="icon">✏️</span>
                          </button>
                        </>
                      )}
                    </div>
                    <button className={`${styles.button} ${styles.btnDanger}`} onClick={() => handleRemoveStep(step.id)}>
                      <span className="icon">🗑</span>
                    </button>
                  </div>
                ))
              )}
            </div>

            <div className={styles.addStepForm}>
              <input
                type="text"
                placeholder={t('home.stepPlaceholder')}
                value={newStepDescription}
                onChange={(e) => setNewStepDescription(e.target.value)}
                onKeyPress={(e) => {
                  if (e.key === 'Enter') {
                    handleAddStep();
                  }
                }}
              />
              <button className={`${styles.button} ${styles.btnAddStep}`} onClick={handleAddStep}>
                {t('home.addStep')}
              </button>
            </div>

            <div className={styles.buttonGroup}>
              {error && (
                <div className={styles.errorMessage}>
                  {error}
                </div>
              )}
              {success && (
                <div className={styles.successMessage}>
                  {success}
                </div>
              )}
              <button
                className={`${styles.button} ${styles.btnRunTest}`}
                onClick={isLoading ? handleStopTest : handleRunTest}
              >
                {isLoading ? (
                  <>
                    <span className={styles.spinner} aria-hidden="true" />
                    {t('home.stopTest')}
                  </>
                ) : (
                  <>
                    {t('home.runTest')}
                    <span aria-hidden="true" className={styles.runArrow}>›</span>
                  </>
                )}
              </button>
            </div>
          </div>
          </>
          )}
        </div>
      </div>
    </div>
  );
}

export default Home;
