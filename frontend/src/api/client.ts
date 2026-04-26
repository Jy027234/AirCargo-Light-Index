import axios, { type AxiosError, type AxiosRequestConfig } from 'axios'

const client = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Retry configuration
const MAX_RETRIES = 2
const RETRY_DELAY_MS = 1000
const RETRY_STATUS_CODES = new Set([408, 429, 500, 502, 503, 504])

function sleep(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

async function retryRequest<T>(config: AxiosRequestConfig, attempt = 0): Promise<T> {
  try {
    const response = await client.request(config)
    return response as T
  } catch (error) {
    const axiosError = error as AxiosError
    const status = axiosError.response?.status
    const isNetworkError = !axiosError.response && axiosError.code !== 'ECONNABORTED'

    if ((status && RETRY_STATUS_CODES.has(status)) || isNetworkError) {
      if (attempt < MAX_RETRIES) {
        const delay = RETRY_DELAY_MS * (attempt + 1)
        await sleep(delay)
        return retryRequest(config, attempt + 1)
      }
    }
    throw error
  }
}

client.interceptors.request.use((config) => {
  // Dynamic timeout for file uploads
  if (config.headers?.['Content-Type'] === 'multipart/form-data') {
    config.timeout = 180000
  }
  return config
})

client.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    let message = '请求失败'
    if (error.code === 'ECONNABORTED') {
      message = '请求超时，请稍后重试'
    } else if (!error.response) {
      message = '网络错误，请检查后端服务是否运行'
    } else {
      const data = error.response.data as any
      message = data?.message || data?.detail || `请求失败 (${error.response.status})`
    }
    return Promise.reject(new Error(message))
  }
)

export { retryRequest }
export default client
