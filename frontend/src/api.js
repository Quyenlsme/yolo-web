// Rỗng khi chạy Docker: gọi /api/... cùng origin, nginx chuyển tiếp tới backend.
// Trên cloud: URL HTTPS công khai của backend, đặt lúc build.
const BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

export const resolveUrl = (path) => BASE + path

export async function getConfig() {
  const response = await fetch(resolveUrl('/api/config'))
  if (!response.ok) throw new Error(`Máy chủ trả mã ${response.status}`)
  return response.json()
}

// Dùng XMLHttpRequest vì fetch không báo được tiến độ upload.
export function detect(kind, file, conf, onUploadProgress) {
  return new Promise((resolve, reject) => {
    const form = new FormData()
    form.append('file', file)
    form.append('conf', conf)

    const xhr = new XMLHttpRequest()
    const start = performance.now()
    let uploadedAt = start
    xhr.open('POST', resolveUrl(`/api/detect/${kind}`))
    // Header tự đặt giúp tìm request trong log backend. Khi khác origin, nó cũng khiến
    // trình duyệt gửi preflight OPTIONS trước POST.
    xhr.setRequestHeader('X-Request-ID', Math.random().toString(16).slice(2, 14))
    xhr.responseType = 'json'
    xhr.upload.onprogress = (e) => e.lengthComputable && onUploadProgress(e.loaded / e.total)
    xhr.upload.onload = () => {
      uploadedAt = performance.now()
      onUploadProgress(1)
    }
    xhr.onload = () => {
      if (xhr.status === 200 && xhr.response) {
        resolve({ ...xhr.response, upload_ms: uploadedAt - start, total_ms: performance.now() - start })
      } else {
        const detail = xhr.response?.detail
        const message = typeof detail === 'string' ? detail : 'Yêu cầu không hợp lệ.'
        reject(new Error(xhr.response ? `${message} (mã ${xhr.status})` : `Máy chủ trả mã ${xhr.status}.`))
      }
    }
    xhr.onerror = () =>
      reject(new Error('Không kết nối được máy chủ, hoặc trình duyệt chặn do CORS. Xem tab Console và Network.'))
    xhr.send(form)
  })
}
