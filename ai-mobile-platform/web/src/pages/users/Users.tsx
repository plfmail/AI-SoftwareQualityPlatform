import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useLanguage } from '../../i18n/useLanguage';
import './Users.module.css';

interface User {
  id: string;
  username: string;
  email: string;
  phone: string;
  department: string;
  role: string;
  status: boolean;
  createdAt: string;
}

interface UserListResponse {
  code: number;
  msg: string;
  data: {
    users: User[];
    total: number;
  };
}

const Users: React.FC = () => {
  const { t } = useLanguage();
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(false);
  const [showModal, setShowModal] = useState(false);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchUsers();
  }, []);

  const fetchUsers = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await axios.get<UserListResponse>('/api/users');
      if (response.data.code === 200) {
        setUsers(response.data.data.users);
      } else {
        setError(response.data.msg);
      }
    } catch (err) {
      if (axios.isAxiosError(err)) {
        setError(err.response?.data?.msg || err.message);
      } else {
        setError('Failed to fetch users');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = async () => {
    if (!username.trim()) {
      setError('Username is required');
      return;
    }
    if (password.length < 6) {
      setError('Password must be at least 6 characters');
      return;
    }

    try {
      const response = await axios.post('/api/users', {
        username: username.trim(),
        password,
      });
      if (response.data.code === 200) {
        setShowModal(false);
        setUsername('');
        setPassword('');
        fetchUsers();
      } else {
        setError(response.data.msg);
      }
    } catch (err) {
      if (axios.isAxiosError(err)) {
        setError(err.response?.data?.msg || err.message);
      } else {
        setError('Failed to create user');
      }
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm('Are you sure you want to delete this user?')) {
      return;
    }

    try {
      const response = await axios.delete(`/api/users/${id}`);
      if (response.data.code === 200) {
        fetchUsers();
      } else {
        setError(response.data.msg);
      }
    } catch (err) {
      if (axios.isAxiosError(err)) {
        setError(err.response?.data?.msg || err.message);
      } else {
        setError('Failed to delete user');
      }
    }
  };

  return (
    <div className="page-container">
      <div className="page-header">
        <h1>{t('users.title')}</h1>
        <button className="btn-primary" onClick={() => setShowModal(true)}>
          + {t('users.addUser')}
        </button>
      </div>

      {error && (
        <div className="error-message">
          {error}
          <button onClick={() => setError(null)}>×</button>
        </div>
      )}

      {loading ? (
        <div className="loading">Loading...</div>
      ) : users.length === 0 ? (
        <div className="empty-state">
          <p>{t('users.noUsers')}</p>
        </div>
      ) : (
        <table className="users-table">
          <thead>
            <tr>
              <th>{t('users.username')}</th>
              <th>{t('users.email')}</th>
              <th>{t('users.phone')}</th>
              <th>{t('users.department')}</th>
              <th>{t('users.role')}</th>
              <th>{t('users.createdAt')}</th>
              <th>{t('users.actions')}</th>
            </tr>
          </thead>
          <tbody>
            {users.map(user => (
              <tr key={user.id}>
                <td>{user.username}</td>
                <td>{user.email || '-'}</td>
                <td>{user.phone || '-'}</td>
                <td>{user.department || '-'}</td>
                <td>{user.role}</td>
                <td>{new Date(user.createdAt).toLocaleDateString()}</td>
                <td>
                  <button
                    className="btn-danger btn-small"
                    onClick={() => handleDelete(user.id)}
                  >
                    {t('users.delete')}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {showModal && (
        <div className="modal-overlay" onClick={() => setShowModal(false)}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <h2>{t('users.addUser')}</h2>
            <div className="form-group">
              <label>{t('users.username')} *</label>
              <input
                type="text"
                value={username}
                onChange={e => setUsername(e.target.value)}
                placeholder={t('users.usernamePlaceholder')}
              />
            </div>
            <div className="form-group">
              <label>{t('users.password')} *</label>
              <input
                type="password"
                value={password}
                onChange={e => setPassword(e.target.value)}
                placeholder={t('users.passwordPlaceholder')}
              />
            </div>
            <div className="modal-actions">
              <button className="btn-secondary" onClick={() => setShowModal(false)}>
                {t('users.cancel')}
              </button>
              <button className="btn-primary" onClick={handleCreate}>
                {t('users.create')}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default Users;
