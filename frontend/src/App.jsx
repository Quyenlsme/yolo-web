import { useEffect, useState } from 'react'
import { detect, getConfig, resolveUrl } from './api.js'

const seconds = (ms) => `${(ms / 1000).toFixed(2)} s`

export default function App() {
  const [limits, setLimits] = useState(null)
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState('')
  const [conf, setConf] = useState(0.25)
  const [progress, setProgress] = useState(null) // null = rảnh, 0..1 = đang upload, 1 = đang xử lý
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)

  useEffect(() => {
    getConfig()
      .then((c) => {
        setLimits(c)
        setConf(c.default_conf)
      })
      .catch(() => setError('Chưa kết nối được máy chủ. Bản cloud có thể đang khởi động, chờ khoảng 1 phút rồi tải lại trang.'))
  }, [])

  const isVideo = /\.mp4$/i.test(file?.name ?? '')
  const busy = progress !== null

  function choose(event) {
    const chosen = event.target.files[0]
    if (!chosen) return
    setResult(null)
    setError('')
    setFile(null)
    const video = /\.mp4$/i.test(chosen.name)
    if (!video && !/\.(jpe?g|png)$/i.test(chosen.name)) {
      setError('Chỉ hỗ trợ ảnh JPG, JPEG, PNG và video MP4.')
      return
    }
    const max = video ? limits?.max_video_mb : limits?.max_image_mb
    if (max && chosen.size > max * 1024 * 1024) {
      setError(`File ${(chosen.size / 1024 / 1024).toFixed(1)} MB, vượt giới hạn ${max} MB.`)
      return
    }
    URL.revokeObjectURL(preview) // giải phóng ảnh xem trước cũ
    setPreview(URL.createObjectURL(chosen))
    setFile(chosen)
  }

  async function submit(event) {
    event.preventDefault()
    setError('')
    setResult(null)
    setProgress(0)
    try {
      const data = await detect(isVideo ? 'video' : 'image', file, conf, setProgress)
      setResult({ ...data, isVideo })
    } catch (e) {
      setError(e.message)
    } finally {
      setProgress(null)
    }
  }

  return (
    <main>
      <header>
        <h1>Phát hiện đối tượng</h1>
        <p>
          Chọn một ảnh hoặc video ngắn, YOLO sẽ khoanh các đối tượng tìm thấy.
          {limits && ` Ảnh tối đa ${limits.max_image_mb} MB, video MP4 tối đa ${limits.max_video_mb} MB và ${limits.max_video_seconds} giây.`}
        </p>
      </header>

      <form onSubmit={submit}>
        <label className="field">
          Ảnh hoặc video
          <input type="file" accept=".jpg,.jpeg,.png,.mp4" onChange={choose} disabled={busy} />
        </label>
        <label className="field">
          Ngưỡng độ tin cậy: {Number(conf).toFixed(2)}
          <input type="range" min="0.05" max="0.95" step="0.05" value={conf}
            onChange={(e) => setConf(e.target.value)} disabled={busy} />
        </label>
        <button disabled={!file || busy}>{busy ? 'Đang xử lý' : 'Phát hiện'}</button>
      </form>

      <div aria-live="polite">
        {busy && (
          <p className="status">
            <progress value={progress < 1 ? progress : undefined} />
            {progress < 1
              ? `Đang tải lên ${Math.round(progress * 100)}%`
              : `YOLO đang xử lý${isVideo ? ' từng khung hình, có thể mất vài phút' : ''}`}
          </p>
        )}
      </div>
      {error && <p className="error" role="alert">{error}</p>}

      <section className="media">
        {file && (
          <figure>
            <figcaption>Bản gốc</figcaption>
            {isVideo ? <video key={preview} src={preview} controls /> : <img src={preview} alt="Ảnh đã chọn" />}
          </figure>
        )}
        {result && (
          <figure>
            <figcaption>Kết quả</figcaption>
            {result.isVideo
              ? <video src={resolveUrl(result.video_url)} controls />
              : <img src={result.image} alt={`Ảnh kết quả có ${result.count} đối tượng`} />}
          </figure>
        )}
      </section>

      {result && <Result data={result} />}
    </main>
  )
}

function Result({ data }) {
  return (
    <section>
      <h2>{data.isVideo ? `Đã xử lý ${data.frames} khung hình` : `Tìm thấy ${data.count} đối tượng`}</h2>
      <p>
        Upload {seconds(data.upload_ms)}, YOLO xử lý {seconds(data.processing_ms)}, tổng cộng {seconds(data.total_ms)}.
        {data.isVideo && <> <a href={resolveUrl(data.video_url)} download>Tải video kết quả</a> (giữ trong {data.expires_in_s / 60} phút).</>}
      </p>
      {data.isVideo ? (
        <Table head={['Lớp', 'Nhiều nhất trong một khung', 'Số khung có mặt', 'Tổng lượt phát hiện']}
          rows={data.summary.map((s) => [s.label, s.max_in_frame, s.frames_with, s.total_detections])} />
      ) : (
        <Table head={['Lớp', 'Độ tin cậy', 'Toạ độ (x1, y1, x2, y2)']}
          rows={data.detections.map((d) => [d.label, `${(d.confidence * 100).toFixed(1)}%`,
            [d.box.x1, d.box.y1, d.box.x2, d.box.y2].map(Math.round).join(', ')])} />
      )}
      <p className="note">Mô hình có thể nhầm hoặc bỏ sót, hãy xem độ tin cậy khi đọc kết quả.</p>
    </section>
  )
}

function Table({ head, rows }) {
  if (!rows.length) return <p>Không có đối tượng nào vượt ngưỡng. Thử giảm ngưỡng độ tin cậy.</p>
  return (
    <div className="table">
      <table>
        <thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody>
      </table>
    </div>
  )
}
