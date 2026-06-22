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
      message.error(t('playwright.usermanage.fetchUsersFailed'))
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
      console.error(t('playwright.usermanage.fetchRolesFailed'), e)
    }
  }

  const handleCreate = () => {
    setEditingUser(null)
    setModalTitle(t('playwright.usermanage.createUser'))
    form.resetFields()
    setModalVisible(true)
  }

  const handleEdit = (record) => {
    setEditingUser(record)
    setModalTitle(t('playwright.usermanage.editUser'))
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
        message.success(t('playwright.usermanage.userInfoUpdated'))
      } else {
        await userApi.create(values)
        message.success(t('playwright.usermanage.userCreated'))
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
      message.success(t('playwright.usermanage.passwordReset'))
      setPwdModalVisible(false)
    } catch (e) {
      if (e.message) message.error(e.message)
    }
  }

  const handleToggleStatus = async (record) => {
    try {
      await userApi.toggleStatus(record.id, { status: !record.status })
      message.success(t('playwright.usermanage.userToggle', { status: !record.status ? t('playwright.usermanage.enabled') : t('playwright.usermanage.disabled') }))
      fetchUsers()
    } catch (e) {
      message.error(t('playwright.usermanage.operationFailed'))
    }
  }

  const handleDelete = async (record) => {
    try {
      await userApi.delete(record.id)
      message.success(t('playwright.usermanage.userDeleted'))
      fetchUsers()
    } catch (e) {
      message.error(t('playwright.usermanage.deleteFailed'))
    }
  }

  const handleChangeRole = async (userId, newRole) => {
    try {
      await userApi.changeRole(userId, { role: newRole })
      message.success(t('playwright.usermanage.roleChanged'))
      fetchUsers()
    } catch (e) {
      message.error(t('playwright.usermanage.roleChangeFailed'))
    }
  }

  const columns = [
    {
      title: t('playwright.usermanage.username'),
      dataIndex: 'username',
      key: 'username',
      render: (text, record) => (
        <Space>
          <UserOutlined style={{ color: '#1890ff' }} />
          <Text strong>{text}</Text>
          {!record.status && <Tag color="red">{t('playwright.usermanage.disabledTag')}</Tag>}
        </Space>
      )
    },
    {
      title: t('playwright.usermanage.email'),
      dataIndex: 'email',
      key: 'email',
      render: (text) => text || '-'
    },
    {
      title: t('playwright.usermanage.department'),
      dataIndex: 'department',
      key: 'department',
      render: (text) => text || '-'
    },
    {
      title: t('playwright.usermanage.role'),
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
      title: t('playwright.usermanage.userStatus'),
      dataIndex: 'status',
      key: 'status',
      width: 90,
      align: 'center',
      render: (status, record) => (
        <Switch
          checked={status}
          size="small"
          checkedChildren={t("playwright.usermanage.enabled")}
          unCheckedChildren={t("playwright.usermanage.disabled")}
          onChange={() => handleToggleStatus(record)}
        />
      )
    },
    {
      title: t('playwright.usermanage.lastLogin'),
      dataIndex: 'last_login_at',
      key: 'last_login_at',
      width: 170,
      render: (text) => text ? new Date(text).toLocaleString() : '-'
    },
    {
      title: t('playwright.usermanage.action'),
      key: 'action',
      width: 200,
      fixed: 'right',
      render: (_, record) => (
        <Space size={4}>
          <Tooltip title={t("playwright.usermanage.editInfo")}>
            <Button icon={<EditOutlined />} size="small" onClick={() => handleEdit(record)} />
          </Tooltip>
          <Tooltip title={t("playwright.usermanage.resetPassword")}>
            <Button icon={<LockOutlined />} size="small" onClick={() => handleResetPassword(record)} />
          </Tooltip>
          <Popconfirm
            title={t("playwright.usermanage.confirmDeleteUser")}
            description={t('playwright.usermanage.deleteUserDesc', { name: record.username })}
            onConfirm={() => handleDelete(record)}
            okText={t("playwright.reports.delete")}
            cancelText={t("playwright.reports.cancel")}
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
            <TeamOutlined style={{ color: '#1890ff', fontSize: 18 }} />
            <span style={{ fontWeight: 600 }}>{t("playwright.usermanage.userMgmt")}</span>
            <Tag color="blue">{total}</Tag>
          </Space>
        }
        extra={
          <Button type="primary" icon={<PlusOutlined />} onClick={handleCreate}>
            {t('playwright.usermanage.createUser')}
          </Button>
        }
        bordered={false}
        style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)' }}
      >
        <Space style={{ marginBottom: 16 }}>
          <Input
            prefix={<SearchOutlined style={{ color: '#bfbfbf' }} />}
            placeholder={t("playwright.usermanage.searchUser")}
            allowClear
            value={keyword}
            onChange={(e) => { setKeyword(e.target.value); setPage(1) }}
            style={{ width: 240 }}
          />
          <Select
            placeholder={t("playwright.usermanage.roleFilter")}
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
            showTotal: (totalNum) => `${t('playwright.reports.totalRecords', { total: totalNum })}`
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
        okText={editingUser ? t("playwright.usermanage.save") : t("playwright.usermanage.create")}
        width={520}
      >
        <Form form={form} layout="vertical">
          {!editingUser && (
            <>
              <Form.Item
                label={t("playwright.usermanage.username")}
                name="username"
                rules={[{ required: true, message: t('playwright.usermanage.enterUsername') }]}
              >
                <Input placeholder={t("playwright.usermanage.username")} />
              </Form.Item>
              <Form.Item
                label={t("playwright.usermanage.password")}
                name="password"
                rules={[
                  { required: true, message: t('playwright.usermanage.enterPassword') },
                  { min: 8, message: t('playwright.usermanage.passwordMinLen') }
                ]}
              >
                <Input.Password placeholder={t("playwright.usermanage.atLeast8")} />
              </Form.Item>
            </>
          )}
          <Form.Item label={t("playwright.usermanage.email")} name="email">
            <Input placeholder={t("playwright.usermanage.email")} />
          </Form.Item>
          <Form.Item label={t("playwright.usermanage.phone")} name="phone">
            <Input placeholder={t("playwright.usermanage.phone")} />
          </Form.Item>
          <Form.Item label={t("playwright.usermanage.department")} name="department">
            <Input placeholder={t("playwright.usermanage.departmentTeam")} />
          </Form.Item>
          <Form.Item label={t("playwright.usermanage.remark")} name="description">
            <Input placeholder={t("playwright.usermanage.userRemark")} />
          </Form.Item>
          {!editingUser && (
            <Form.Item
              label={t("playwright.usermanage.role")}
              name="role"
              initialValue="test_engineer"
              rules={[{ required: true }]}
            >
              <Select placeholder={t("playwright.usermanage.selectRole")}>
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
        title={t("playwright.usermanage.resetPassword")}
        open={pwdModalVisible}
        onOk={handleSubmitPassword}
        onCancel={() => setPwdModalVisible(false)}
        okText={t("playwright.usermanage.confirmReset")}
      >
        <Form form={pwdForm} layout="vertical">
          <Form.Item
            label={t("playwright.usermanage.newPassword")}
            name="password"
            rules={[
              { required: true, message: t('playwright.usermanage.enterNewPassword') },
              { min: 8, message: t('playwright.usermanage.passwordMinLen') }
            ]}
          >
            <Input.Password placeholder={t("playwright.usermanage.atLeast8")} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}

export default UserManage
