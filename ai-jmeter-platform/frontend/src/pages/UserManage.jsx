import React, { useState, useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import {
  Card, Table, Button, Input, Space, Tag, Modal, Form,
  Select, message, Popconfirm, Tooltip, Switch, Divider, Typography
} from 'antd'
import {
  PlusOutlined, SearchOutlined, EditOutlined,
  DeleteOutlined, LockOutlined, UserOutlined, TeamOutlined
} from '@ant-design/icons'
import { userApi } from '../services/api'

const { Title, Text } = Typography

function UserManage() {
  const { t } = useTranslation()
  const [users, setUsers] = useState([])
  const [loading, setLoading] = useState(false)
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [pageSize] = useState(10)
  const [keyword, setKeyword] = useState('')
  const [roleFilter, setRoleFilter] = useState('')
  const [roles, setRoles] = useState([])

  const [modalVisible, setModalVisible] = useState(false)
  const [modalTitle, setModalTitle] = useState('')
  const [editingUser, setEditingUser] = useState(null)
  const [form] = Form.useForm()
  const [submitting, setSubmitting] = useState(false)

  const [pwdModalVisible, setPwdModalVisible] = useState(false)
  const [pwdForm] = Form.useForm()
  const [pwdUserId, setPwdUserId] = useState(null)

  useEffect(() => {
    fetchUsers()
    fetchRoles()
  }, [page, keyword, roleFilter])

  const fetchUsers = async () => {
    setLoading(true)
    try {
      const res = await userApi.list({
        page,
        page_size: pageSize,
        keyword,
        role: roleFilter
      })
      if (res.code === 200) {
        setUsers(res.data.list)
        setTotal(res.data.total)
      }
    } catch (e) {
      message.error(t('usermanage.fetchUsersFailed'))
    } finally {
      setLoading(false)
    }
  }

  const fetchRoles = async () => {
    try {
      const res = await userApi.roles()
      if (res.code === 200) {
        setRoles(res.data)
      }
    } catch (e) {
      console.error('获取角色列表失败', e)
    }
  }

  const handleCreate = () => {
    setEditingUser(null)
    setModalTitle(t('usermanage.createUser'))
    form.resetFields()
    setModalVisible(true)
  }

  const handleEdit = (record) => {
    setEditingUser(record)
    setModalTitle(t('usermanage.editUser'))
    form.setFieldsValue({
      email: record.email,
      phone: record.phone,
      department: record.department,
      description: record.description
    })
    setModalVisible(true)
  }

  const handleSubmit = async () => {
    try {
      const values = await form.validateFields()
      setSubmitting(true)
      if (editingUser) {
        await userApi.update(editingUser.id, values)
        message.success(t('usermanage.updateSuccess'))
      } else {
        await userApi.create(values)
        message.success(t('usermanage.createSuccess'))
      }
      setModalVisible(false)
      fetchUsers()
    } catch (e) {
      if (e.message) message.error(e.message)
    } finally {
      setSubmitting(false)
    }
  }

  const handleResetPassword = (record) => {
    setPwdUserId(record.id)
    pwdForm.resetFields()
    setPwdModalVisible(true)
  }

  const handleSubmitPassword = async () => {
    try {
      const values = await pwdForm.validateFields()
      await userApi.resetPassword(pwdUserId, values)
      message.success(t('usermanage.passwordResetSuccess'))
      setPwdModalVisible(false)
    } catch (e) {
      if (e.message) message.error(e.message)
    }
  }

  const handleToggleStatus = async (record) => {
    try {
      await userApi.toggleStatus(record.id, { status: !record.status })
      message.success(t(!record.status ? 'usermanage.userEnabled' : 'usermanage.userDisabled'))
      fetchUsers()
    } catch (e) {
      message.error(t('usermanage.operationFailed'))
    }
  }

  const handleDelete = async (record) => {
    try {
      await userApi.delete(record.id)
      message.success(t('usermanage.userDeleted'))
      fetchUsers()
    } catch (e) {
      message.error(t('usermanage.deleteFailed'))
    }
  }

  const handleChangeRole = async (userId, newRole) => {
    try {
      await userApi.changeRole(userId, { role: newRole })
      message.success(t('usermanage.roleChangeSuccess'))
      fetchUsers()
    } catch (e) {
      message.error(t('usermanage.roleChangeFailed'))
    }
  }

  const columns = [
    {
      title: t('usermanage.username'),
      dataIndex: 'username',
      key: 'username',
      render: (text, record) => (
        <Space>
          <UserOutlined style={{ color: '#4facfe' }} />
          <Text strong>{text}</Text>
          {!record.status && <Tag color="red">{t('usermanage.disabled')}</Tag>}
        </Space>
      )
    },
    {
      title: t('usermanage.email'),
      dataIndex: 'email',
      key: 'email',
      render: (text) => text || '-'
    },
    {
      title: t('usermanage.department'),
      dataIndex: 'department',
      key: 'department',
      render: (text) => text || '-'
    },
    {
      title: t('usermanage.role'),
      dataIndex: 'role',
      key: 'role',
      render: (role, record) => {
        const roleColors = {
          system_admin: 'red',
          test_architect: 'blue',
          test_engineer: 'green'
        }
        return (
          <Select
            value={role}
            size="small"
            style={{ width: 120 }}
            disabled={!record.status}
            onChange={(value) => handleChangeRole(record.id, value)}
          >
            {roles.map(r => (
              <Select.Option key={r.role_code} value={r.role_code}>
                <Tag color={roleColors[r.role_code] || 'default'}>{r.role_name}</Tag>
              </Select.Option>
            ))}
          </Select>
        )
      }
    },
    {
      title: t('usermanage.status'),
      dataIndex: 'status',
      key: 'status',
      width: 90,
      align: 'center',
      render: (status, record) => (
        <Switch
          checked={status}
          size="small"
          checkedChildren={t('usermanage.enabled')}
          unCheckedChildren={t('usermanage.disabled')}
          onChange={() => handleToggleStatus(record)}
        />
      )
    },
    {
      title: t('usermanage.lastLogin'),
      dataIndex: 'last_login_at',
      key: 'last_login_at',
      width: 170,
      render: (text) => text ? new Date(text).toLocaleString() : '-'
    },
    {
      title: t('usermanage.actions'),
      key: 'action',
      width: 200,
      fixed: 'right',
      render: (_, record) => (
        <Space size={4}>
          <Tooltip title={t('usermanage.editInfo')}>
            <Button icon={<EditOutlined />} size="small" onClick={() => handleEdit(record)} />
          </Tooltip>
          <Tooltip title={t('usermanage.resetPasswordTitle')}>
            <Button icon={<LockOutlined />} size="small" onClick={() => handleResetPassword(record)} />
          </Tooltip>
          <Popconfirm
            title={t('usermanage.confirmDeleteUser')}
            description={t('usermanage.deleteUserWarning', { username: record.username })}
            onConfirm={() => handleDelete(record)}
            okText={t('usermanage.delete')}
            cancelText={t('usermanage.cancel')}
            okButtonProps={{ danger: true }}
          >
            <Button icon={<DeleteOutlined />} size="small" danger />
          </Popconfirm>
        </Space>
      )
    }
  ]

  return (
    <div className="fade-in">
      <Card
        title={
          <Space>
            <TeamOutlined style={{ color: '#4facfe', fontSize: 18 }} />
            <span style={{ fontWeight: 600 }}>{t('usermanage.userManagement')}</span>
            <Tag color="blue">{total}</Tag>
          </Space>
        }
        extra={
          <Button type="primary" icon={<PlusOutlined />} onClick={handleCreate}>
            {t('usermanage.createUser')}
          </Button>
        }
        bordered={false}
        style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)' }}
      >
        <Space style={{ marginBottom: 16 }}>
          <Input
            prefix={<SearchOutlined style={{ color: '#bfbfbf' }} />}
            placeholder={t('usermanage.searchPlaceholder')}
            allowClear
            value={keyword}
            onChange={(e) => { setKeyword(e.target.value); setPage(1) }}
            style={{ width: 240 }}
          />
          <Select
            placeholder={t('usermanage.roleFilter')}
            allowClear
            value={roleFilter || undefined}
            onChange={(v) => { setRoleFilter(v || ''); setPage(1) }}
            style={{ width: 140 }}
          >
            {roles.map(r => (
              <Select.Option key={r.role_code} value={r.role_code}>{r.role_name}</Select.Option>
            ))}
          </Select>
        </Space>

        <Table
          dataSource={users}
          columns={columns}
          rowKey="id"
          loading={loading}
          pagination={{
            current: page,
            pageSize,
            total,
            onChange: (p) => setPage(p),
            showSizeChanger: false,
            showTotal: (totalNum) => `${t('usermanage.totalItems', { count: totalNum })}`
          }}
          size="small"
          scroll={{ x: 900 }}
        />
      </Card>

      {/* 创建/编辑用户弹窗 */}
      <Modal
        title={modalTitle}
        open={modalVisible}
        onOk={handleSubmit}
        onCancel={() => setModalVisible(false)}
        confirmLoading={submitting}
        okText={editingUser ? t('usermanage.save') : t('usermanage.create')}
        width={520}
      >
        <Form form={form} layout="vertical">
          {!editingUser && (
            <>
              <Form.Item
                label={t('usermanage.username')}
                name="username"
                rules={[{ required: true, message: t('usermanage.pleaseEnterUsername') }]}
              >
                <Input placeholder={t('usermanage.usernamePlaceholder')} />
              </Form.Item>
              <Form.Item
                label={t('usermanage.password')}
                name="password"
                rules={[
                  { required: true, message: t('usermanage.pleaseEnterPassword') },
                  { min: 8, message: t('usermanage.passwordMinLength') }
                ]}
              >
                <Input.Password placeholder={t('usermanage.passwordMinLenHint')} />
              </Form.Item>
            </>
          )}
          <Form.Item label={t('usermanage.emailLabel')} name="email">
            <Input placeholder={t('usermanage.emailPlaceholder')} />
          </Form.Item>
          <Form.Item label={t('usermanage.phone')} name="phone">
            <Input placeholder={t('usermanage.phonePlaceholder')} />
          </Form.Item>
          <Form.Item label={t('usermanage.departmentLabel')} name="department">
            <Input placeholder={t('usermanage.departmentPlaceholder')} />
          </Form.Item>
          <Form.Item label={t('usermanage.remarks')} name="description">
            <Input placeholder={t('usermanage.remarksPlaceholder')} />
          </Form.Item>
          {!editingUser && (
            <Form.Item
              label={t('usermanage.roleLabel')}
              name="role"
              initialValue="test_engineer"
              rules={[{ required: true }]}
            >
              <Select placeholder={t('usermanage.selectRole')}>
                {roles.map(r => (
                  <Select.Option key={r.role_code} value={r.role_code}>{r.role_name}</Select.Option>
                ))}
              </Select>
            </Form.Item>
          )}
        </Form>
      </Modal>

      {/* 重置密码弹窗 */}
      <Modal
        title={t('usermanage.resetPasswordTitle')}
        open={pwdModalVisible}
        onOk={handleSubmitPassword}
        onCancel={() => setPwdModalVisible(false)}
        okText={t('usermanage.confirmReset')}
      >
        <Form form={pwdForm} layout="vertical">
          <Form.Item
            label={t('usermanage.newPassword')}
            name="password"
            rules={[
              { required: true, message: t('usermanage.pleaseEnterNewPassword') },
              { min: 8, message: t('usermanage.passwordMinLength') }
            ]}
          >
            <Input.Password placeholder={t('usermanage.passwordMinLenHint')} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}

export default UserManage
