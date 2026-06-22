import React, { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Upload, Button, message } from 'antd'
import { UploadOutlined } from '@ant-design/icons'

export function FileUploader({ accept = '.csv', onUpload, maxSize = 10 }) {
  const { t } = useTranslation()
  const [fileList, setFileList] = useState([])

  const props = {
    accept,
    beforeUpload: (file) => {
      const isLtMax = file.size / 1024 / 1024 < maxSize
      if (!isLtMax) {
        message.error(t('playwright.common.fileSizeLimit', { maxSize }))
        return Upload.LIST_IGNORE
      }
      return false
    },
    onChange: ({ file, fileList: newFileList }) => {
      setFileList(newFileList)
      if (file.status === 'done') {
        message.success(t('playwright.common.uploadSuccess', { fileName: file.name }))
        if (onUpload) onUpload(file)
      }
    },
    fileList,
  }

  return (
    <Upload {...props}>
      <Button icon={<UploadOutlined />}>{t('playwright.common.selectFile')}</Button>
    </Upload>
  )
}
