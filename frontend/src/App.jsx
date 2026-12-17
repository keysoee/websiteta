import { useEffect, useRef, useState } from 'react'
import { AlertTriangle, ArrowRight, BarChart3, BriefcaseBusiness, CheckCircle2, ChevronDown, Code2, Database, ExternalLink, Eye, FileText, Filter, Info, Instagram, LoaderCircle, MapPin, Menu, Pencil, Plus, Search, ServerCog, ShieldCheck, SlidersHorizontal, Trash2, UploadCloud, UserRound, Users, X, Youtube } from 'lucide-react'
import logo from './FotoprodiSif.png'

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000'
const AUTH_STORAGE_KEY = 'skillmatch-auth'
const ADMIN_MENU_ITEMS = [
  { id: 'dashboard', label: 'Ringkasan Dashboard', icon: BarChart3 },
  { id: 'master-data', label: 'Master Data MK & SKKNI', icon: Database },
  { id: 'mahasiswa', label: 'Kelola Data Mahasiswa', icon: Users },
  { id: 'akun', label: 'Kelola Akun User', icon: ShieldCheck },
  { id: 'pemetaan', label: 'Pemetaan Profesi dan MK', icon: SlidersHorizontal },
]

function getStoredAuth() {
  try {
    const stored = JSON.parse(localStorage.getItem(AUTH_STORAGE_KEY) || 'null')
    if (!stored || !['admin', 'mahasiswa'].includes(stored.role)) return null
    return stored
  } catch {
    return null
  }
}

function ScoreRing({ value, color = '#0ea5e9', large = false }) {
  return <div className={large ? 'score-ring score-ring-lg' : 'score-ring'} style={{ '--score': `${value * 3.6}deg`, '--ring': color }}><span>{value}<small>%</small></span></div>
}

function CenterNotice({ title, message, kind = 'info', onClose }) {
  useEffect(() => {
    function closeOnEscape(event) {
      if (event.key === 'Escape') onClose()
    }

    document.addEventListener('keydown', closeOnEscape)
    return () => document.removeEventListener('keydown', closeOnEscape)
  }, [onClose])

  const Icon = kind === 'success' ? CheckCircle2 : kind === 'error' ? AlertTriangle : Info

  return <div className="admin-modal-backdrop center-dialog-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
    <section className={`admin-modal center-dialog center-notice is-${kind}`} role={kind === 'error' ? 'alertdialog' : 'dialog'} aria-modal="true" aria-labelledby="center-notice-title" aria-describedby="center-notice-message">
      <div className="center-dialog-icon"><Icon size={25} aria-hidden="true"/></div>
      <h2 id="center-notice-title">{title}</h2>
      <p id="center-notice-message">{message}</p>
      <div className="center-dialog-actions"><button type="button" className="admin-primary-button" autoFocus onClick={onClose}>Mengerti</button></div>
    </section>
  </div>
}

function CenterConfirmModal({ title, message, confirmLabel, pending = false, onCancel, onConfirm }) {
  useEffect(() => {
    function closeOnEscape(event) {
      if (event.key === 'Escape' && !pending) onCancel()
    }

    document.addEventListener('keydown', closeOnEscape)
    return () => document.removeEventListener('keydown', closeOnEscape)
  }, [onCancel, pending])

  return <div className="admin-modal-backdrop center-dialog-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && !pending && onCancel()}>
    <section className="admin-modal mapping-confirm-modal center-dialog center-confirm" role="alertdialog" aria-modal="true" aria-labelledby="center-confirm-title" aria-describedby="center-confirm-message">
      <div className="mapping-confirm-header"><div className="mapping-confirm-icon mapping-clear-icon"><Trash2 size={23} aria-hidden="true"/></div><button type="button" className="admin-modal-close" onClick={onCancel} disabled={pending} aria-label="Tutup konfirmasi"><X size={18}/></button></div>
      <p className="admin-card-label mapping-confirm-eyebrow">KONFIRMASI HAPUS</p>
      <h3 id="center-confirm-title">{title}</h3>
      <p id="center-confirm-message" className="mapping-confirm-description">{message}</p>
      <div className="mapping-confirm-actions">
        <button type="button" className="admin-cancel-button" autoFocus onClick={onCancel} disabled={pending}>Batal</button>
        <button type="button" className="admin-primary-button mapping-danger-button" onClick={onConfirm} disabled={pending}>
          <Trash2 size={16} aria-hidden="true"/>{pending ? 'Menghapus...' : confirmLabel}
        </button>
      </div>
    </section>
  </div>
}

export function App() {
  const storedAuth = getStoredAuth()
  const inputRef = useRef(null)
  const [file, setFile] = useState(null)
  const [previewCourses, setPreviewCourses] = useState(null)
  const [pdfPreviewUrl, setPdfPreviewUrl] = useState('')
  const [pdfPreviewOpen, setPdfPreviewOpen] = useState(false)
  const [clearHistoryOpen, setClearHistoryOpen] = useState(false)
  const [changePasswordOpen, setChangePasswordOpen] = useState(false)
  const [data, setData] = useState(null)
  const [matchingHistory, setMatchingHistory] = useState([])
  const [historyLoading, setHistoryLoading] = useState(false)
  const [historyError, setHistoryError] = useState('')
  const [historyMessage, setHistoryMessage] = useState('')
  const [previewLoading, setPreviewLoading] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [loginOpen, setLoginOpen] = useState(false)
  const [loginRole, setLoginRole] = useState(null)
  const [loginMessage, setLoginMessage] = useState('')
  const [userLoggedIn, setUserLoggedIn] = useState(storedAuth?.role === 'mahasiswa' && Boolean(storedAuth?.sessionToken))
  const [adminLoggedIn, setAdminLoggedIn] = useState(storedAuth?.role === 'admin')
  const [loginSessionToken, setLoginSessionToken] = useState(storedAuth?.sessionToken || '')
  const [loginIdentity, setLoginIdentity] = useState(storedAuth?.identifier || '')
  const [loginDisplayName, setLoginDisplayName] = useState(storedAuth?.displayName || storedAuth?.identifier || '')
  const [activeAdminPanel, setActiveAdminPanel] = useState('dashboard')
  const [adminMenuOpen, setAdminMenuOpen] = useState(false)
  const adminNavigationRef = useRef(null)

  function handleExpiredStudentSession() {
    localStorage.removeItem(AUTH_STORAGE_KEY)
    setUserLoggedIn(false)
    setLoginSessionToken('')
    setMatchingHistory([])
    setData(null)
    setFile(null)
    setPreviewCourses(null)
    setPdfPreviewOpen(false)
    setClearHistoryOpen(false)
    setChangePasswordOpen(false)
    setLoginRole('user')
    setLoginMessage('Sesi login berakhir. Silakan login kembali.')
    setLoginOpen(true)
  }

  useEffect(() => {
    if (!adminMenuOpen) return

    function closeOnEscape(event) {
      if (event.key !== 'Escape') return
      setAdminMenuOpen(false)
      adminNavigationRef.current?.querySelector('.admin-navigation-trigger')?.focus()
    }

    document.addEventListener('keydown', closeOnEscape)
    return () => {
      document.removeEventListener('keydown', closeOnEscape)
    }
  }, [adminMenuOpen])

  useEffect(() => {
    if (!file) {
      setPdfPreviewUrl('')
      return
    }

    const objectUrl = URL.createObjectURL(file)
    setPdfPreviewUrl(objectUrl)
    return () => URL.revokeObjectURL(objectUrl)
  }, [file])

  useEffect(() => {
    if (!pdfPreviewOpen && !clearHistoryOpen) return

    function closeModalsOnEscape(event) {
      if (event.key !== 'Escape') return
      setPdfPreviewOpen(false)
      if (!historyLoading) setClearHistoryOpen(false)
    }

    document.addEventListener('keydown', closeModalsOnEscape)
    return () => document.removeEventListener('keydown', closeModalsOnEscape)
  }, [pdfPreviewOpen, clearHistoryOpen, historyLoading])

  useEffect(() => {
    if (!userLoggedIn || !loginIdentity || !loginSessionToken) {
      setMatchingHistory([])
      setHistoryLoading(false)
      setHistoryError('')
      return
    }

    const controller = new AbortController()
    setHistoryLoading(true)
    setHistoryError('')
    fetch(`${API}/api/student/matching-history?nim=${encodeURIComponent(loginIdentity)}`, {
      headers: { Authorization: `Bearer ${loginSessionToken}` },
      signal: controller.signal,
    })
      .then(async (response) => {
        const result = await response.json()
        if (response.status === 401) handleExpiredStudentSession()
        if (!response.ok) throw new Error(result.detail || 'Riwayat pencocokan gagal dimuat.')
        return result
      })
      .then(setMatchingHistory)
      .catch((historyLoadError) => {
        if (historyLoadError.name !== 'AbortError') setHistoryError(historyLoadError.message)
      })
      .finally(() => {
        if (!controller.signal.aborted) setHistoryLoading(false)
      })

    return () => controller.abort()
  }, [userLoggedIn, loginIdentity, loginSessionToken, data])

  async function previewTranscript(selectedFile) {
    setFile(selectedFile)
    setData(null)
    setPreviewCourses(null)
    setPdfPreviewOpen(true)
    setError('')
    setPreviewLoading(true)
    try {
      const body = new FormData()
      body.append('file', selectedFile)
      body.append('nim', loginIdentity)
      const response = await fetch(`${API}/api/transcript/preview`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${loginSessionToken}` },
        body,
      })
      const result = await response.json()
      if (response.status === 401) handleExpiredStudentSession()
      if (!response.ok) throw new Error(result.detail || 'Ekstraksi transkrip gagal.')
      setPreviewCourses(result.courses)
    } catch (err) {
      setError(err.message)
    } finally {
      setPreviewLoading(false)
    }
  }

  async function analyze(selectedFile) {
    setError('')
    setLoading(true)
    try {
      const body = new FormData()
      body.append('file', selectedFile)
      body.append('nim', loginIdentity)
      const response = await fetch(`${API}/api/analyze`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${loginSessionToken}` },
        body,
      })
      const result = await response.json()
      if (response.status === 401) handleExpiredStudentSession()
      if (!response.ok) throw new Error(result.detail || 'Analisis gagal.')
      setData(result)
    } catch (err) { setError(err.message) } finally { setLoading(false) }
  }

  function resetPreview() {
    setData(null)
    setFile(null)
    setPreviewCourses(null)
    setPdfPreviewOpen(false)
    setError('')
    if (inputRef.current) inputRef.current.value = ''
  }

  async function clearMatchingHistory() {
    setHistoryLoading(true)
    setHistoryError('')
    try {
      const response = await fetch(
        `${API}/api/student/matching-history?nim=${encodeURIComponent(loginIdentity)}`,
        {
          method: 'DELETE',
          headers: { Authorization: `Bearer ${loginSessionToken}` },
        },
      )
      const result = await response.json()
      if (response.status === 401) handleExpiredStudentSession()
      if (!response.ok) throw new Error(result.detail || 'Riwayat pencocokan gagal dihapus.')
      setMatchingHistory([])
      setData(null)
      setFile(null)
      setPreviewCourses(null)
      setPdfPreviewOpen(false)
      setClearHistoryOpen(false)
      setChangePasswordOpen(false)
      setError('')
      setHistoryMessage('Riwayat pencocokan berhasil dihapus.')
    } catch (clearError) {
      setHistoryError(clearError.message)
    } finally {
      setHistoryLoading(false)
    }
  }

  function openLogin() {
    setLoginOpen(true)
    setLoginRole(null)
    setLoginMessage('')
  }

  function selectLoginRole(role) {
    setLoginRole(role)
    setLoginMessage('')
  }

  async function submitLogin(event) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const loginIdentifier = String(form.get(loginRole === 'user' ? 'nim' : 'username') || '').trim()
    const password = String(form.get('password') || '').trim()
    try {
      const response = await fetch(`${API}/api/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          identifier: loginIdentifier,
          password,
          role: loginRole,
        }),
      })
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail || 'Login gagal.')
      const isAdmin = result.role === 'admin'
      const displayName = result.display_name || loginIdentifier
      if (isAdmin) {
        setAdminLoggedIn(true)
        setActiveAdminPanel('dashboard')
      }
      else setUserLoggedIn(true)
      setLoginIdentity(loginIdentifier)
      setLoginDisplayName(displayName)
      setLoginSessionToken(result.session_token || '')
      localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify({
        role: result.role,
        identifier: loginIdentifier,
        displayName,
        sessionToken: result.session_token,
      }))
      setLoginOpen(false)
      setLoginMessage('')
    } catch (loginError) {
      setLoginMessage(loginError.message)
    }
  }

  function logout() {
    setUserLoggedIn(false)
    setAdminLoggedIn(false)
    setActiveAdminPanel('dashboard')
    setAdminMenuOpen(false)
    setLoginIdentity('')
    setLoginDisplayName('')
    setLoginSessionToken('')
    localStorage.removeItem(AUTH_STORAGE_KEY)
    setData(null)
    setFile(null)
    setPreviewCourses(null)
    setPdfPreviewOpen(false)
    setClearHistoryOpen(false)
    setError('')
  }

  return <div className="app-shell min-h-screen text-slate-900">
    <header className="navbar-shell">
      <div className="navbar-inner mx-auto flex max-w-7xl items-center justify-between px-6 py-3">
        <div className="navbar-brand-area">
          {adminLoggedIn && <div className="admin-navigation" ref={adminNavigationRef}><button type="button" className="admin-navigation-trigger" aria-label="Menu fitur administrasi" aria-expanded={adminMenuOpen} aria-controls="admin-feature-menu" onClick={() => setAdminMenuOpen((open) => !open)}><Menu size={19} aria-hidden="true"/></button></div>}
          <a className="brand-group" href="#analisis" aria-label="SkillMatch Prodi SIF - halaman utama"><img className="brand-logo" src={logo} alt="Program Studi Sistem Informasi Universitas Pembangunan Jaya" /><span className="brand-copy"><strong>skillMatch</strong><small>Prodi Sistem Informasi</small></span></a>
        </div>
        {adminLoggedIn ? <div className="admin-navbar-actions"><span className="admin-navbar-identity">Admin</span><button type="button" className="admin-account-trigger" aria-label="Buka akun dan menu fitur" aria-expanded={adminMenuOpen} aria-controls="admin-feature-menu" onClick={() => setAdminMenuOpen(true)}><UserRound size={21} aria-hidden="true"/></button></div> : userLoggedIn ? <div className="user-navbar-actions"><span className="user-navbar-name">{loginDisplayName || loginIdentity}</span><button type="button" className="user-password-trigger" onClick={() => setChangePasswordOpen(true)}>Ganti password</button><button type="button" className="user-logout-button" onClick={logout}>Keluar</button></div> : <button onClick={openLogin} className="rounded-full border border-slate-200 px-4 py-2 text-sm font-semibold hover:border-sky-500 hover:text-sky-700">Login User / Admin</button>}
      </div>
    </header>
    {adminLoggedIn && adminMenuOpen && <div className="admin-menu-layer">
      <button type="button" className="admin-menu-backdrop" aria-label="Tutup menu fitur" onClick={() => setAdminMenuOpen(false)} />
      <aside id="admin-feature-menu" className="admin-feature-menu" role="dialog" aria-modal="true" aria-labelledby="admin-feature-menu-title">
        <div className="admin-feature-menu-heading"><h2 id="admin-feature-menu-title">Menu fitur</h2><button type="button" aria-label="Tutup menu fitur" onClick={() => setAdminMenuOpen(false)}><X size={20} aria-hidden="true"/></button></div>
        <nav aria-label="Navigasi administrasi">{ADMIN_MENU_ITEMS.map(({ id, label, icon: Icon }) => <button type="button" key={id} className={activeAdminPanel === id ? 'is-active' : ''} aria-current={activeAdminPanel === id ? 'page' : undefined} onClick={() => { setActiveAdminPanel(id); setAdminMenuOpen(false); window.scrollTo({ top: 0, behavior: 'smooth' }) }}><Icon size={20} aria-hidden="true"/><span>{label}</span></button>)}</nav>
        <div className="admin-menu-account"><div className="admin-menu-account-name"><UserRound size={20} aria-hidden="true"/><span>Admin</span></div><button type="button" className="admin-menu-logout" onClick={logout}>Keluar</button></div>
      </aside>
    </div>}
    <main className={adminLoggedIn ? `admin-main${activeAdminPanel === 'dashboard' ? '' : ' admin-main-feature'}` : `mx-auto max-w-7xl px-6 pb-20 ${userLoggedIn && !data ? 'pt-4' : 'pt-16'}`}>
      {adminLoggedIn && <AdminDashboard activePanel={activeAdminPanel} currentAdminUsername={loginIdentity} />}
      {!adminLoggedIn && !data && !userLoggedIn && <section id="analisis" className="hero-section"><div className="hero-copy"><h1 className="max-w-5xl text-6xl font-bold leading-[.98] tracking-tight text-slate-950 md:text-[6.5rem]">Temukan arah karier dari transkrip <span className="hero-title-3d">Nilai.</span></h1><p className="hero-description mt-8 max-w-2xl text-lg leading-8 text-slate-500">Aplikasi ini membaca mata kuliah berdasarkan nilai akademikmu, lalu mengubahnya menjadi rekomendasi profesi IT dan lowongan yang relevan.</p><p className="hero-support-text">Berbasis SKKNI, mencakup 6 profil profesi IT, dengan rekomendasi berbasis kompetensi.</p><div className="hero-roles"><span>Sistem Analis</span><span>Bisnis Analis</span><span>Data Analis</span><span>Frontend Developer</span><span>Backend Developer</span><span>Software Quality Assurance</span></div></div></section>}
      {!adminLoggedIn && !data && userLoggedIn && <section id="analisis" className="user-upload-page">
        {previewCourses ? <section className="extraction-preview panel" aria-labelledby="extraction-preview-title">
          <div className="extraction-preview-heading">
            <div>
              <p className="text-xs font-bold tracking-widest text-sky-700">PREVIEW EKSTRAKSI TRANSKRIP</p>
              <h2 id="extraction-preview-title" className="mt-1 text-xl font-bold">Tinjau hasil ekstraksi</h2>
              <p className="mt-1 text-sm text-slate-500">Pastikan mata kuliah dan nilai yang terbaca sudah sesuai sebelum pencocokan.</p>
            </div>
            <div className="extraction-preview-file-actions">
              <span className="extraction-preview-filename">{file?.name}</span>
              <button type="button" className="extraction-pdf-open" onClick={() => setPdfPreviewOpen(true)} disabled={!pdfPreviewUrl}>
                <Eye size={16} aria-hidden="true"/> Lihat isi PDF
              </button>
            </div>
          </div>
          <div className="extraction-table-wrap">
            <table className="extraction-table">
              <thead><tr><th>No.</th><th>Mata kuliah</th><th>SKS</th><th>Nilai huruf</th><th>Nilai angka</th></tr></thead>
              <tbody>{previewCourses.map((course, index) => (
                <tr key={`${course.code}-${index}`}>
                  <td>{index + 1}</td>
                  <td><span className="font-semibold">{course.name}</span><small>{course.code}</small></td>
                  <td>{course.credit}</td>
                  <td><span className="extraction-grade">{course.grade}</span></td>
                  <td>{Number(course.grade_point).toFixed(2)}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
          <p className="extraction-preview-count">{previewCourses.length} mata kuliah dikenali</p>
          {previewCourses.length < 2 && <p className="extraction-preview-warning" role="status">Minimal dua mata kuliah yang dikenali diperlukan untuk pencocokan. Kamu bisa memilih file lain.</p>}
          {error && <p className="admin-error" role="alert">{error}</p>}
          <div className="extraction-preview-actions">
            <button type="button" className="extraction-continue" disabled={loading || previewCourses.length < 2} onClick={() => file && analyze(file)}>
              {loading ? <LoaderCircle className="animate-spin" size={18}/> : null}
              {loading ? 'Mencocokkan...' : 'Lanjutkan pencocokan'}
            </button>
            <button type="button" className="extraction-reselect" disabled={loading} onClick={resetPreview}>Pilih file lain</button>
          </div>
        </section> : <div className="upload-card" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); const dropped = e.dataTransfer.files[0]; if (dropped) previewTranscript(dropped) }}>
          <div className="upload-icon">{previewLoading ? <LoaderCircle className="animate-spin" size={28}/> : <UploadCloud size={28}/>}</div>
          <h2 className="mt-5 text-xl font-bold">{previewLoading ? 'Mengekstrak transkrip...' : 'Unggah transkrip akademik'}</h2>
          <p className="mt-2 text-sm text-slate-500">PDF, maksimal 10 MB</p>
          <button disabled={previewLoading} onClick={() => inputRef.current?.click()} className="mt-7 flex w-full items-center justify-center gap-2 rounded-xl bg-slate-950 px-5 py-3.5 font-semibold text-white transition hover:bg-sky-700 disabled:opacity-60">
            {previewLoading ? <LoaderCircle className="animate-spin" size={18}/> : <FileText size={18}/>} {previewLoading ? 'Mengekstrak...' : 'Pilih file PDF'}
          </button>
          <input ref={inputRef} type="file" accept="application/pdf" hidden onChange={(event) => {
            const selectedFile = event.target.files?.[0]
            if (selectedFile) previewTranscript(selectedFile)
            event.target.value = ''
          }}/>
          <p className="mt-4 text-center text-xs text-slate-400">atau tarik dan lepas file di sini</p>
          {error && <p className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700" role="alert">{error}</p>}
        </div>}
        <section className="matching-history panel" aria-labelledby="matching-history-title">
          <div className="matching-history-heading">
            <div>
              <p className="text-xs font-bold tracking-widest text-sky-700">TERSIMPAN DI AKUN</p>
              <h2 id="matching-history-title" className="mt-1 text-xl font-bold">Riwayat pencocokan</h2>
              <p className="mt-1 text-sm text-slate-500">Hasil tetap tersimpan saat kamu keluar dan masuk kembali.</p>
            </div>
            <button type="button" className="matching-history-clear" onClick={() => { setHistoryError(''); setHistoryMessage(''); setClearHistoryOpen(true) }} disabled={historyLoading}>
              <Trash2 size={16} aria-hidden="true"/> Hapus riwayat
            </button>
          </div>
          {historyError && <p className="admin-error" role="alert">{historyError}</p>}
          {historyLoading ? <p className="matching-history-empty">Memuat riwayat pencocokan...</p> : matchingHistory.length ? <div className="matching-history-list">
            {matchingHistory.map((entry) => (
              <article className="matching-history-item" key={entry.id}>
                <div className="matching-history-item-copy">
                  <h3>{entry.filename}</h3>
                  <p>{entry.created_at ? new Date(entry.created_at).toLocaleString('id-ID') : 'Tanggal tidak tersedia'} · {entry.courses.length} mata kuliah</p>
                  <span>{entry.top_profile ? `Rekomendasi utama: ${entry.top_profile.name}` : 'Belum ada profesi yang cocok'}</span>
                </div>
                <button type="button" className="matching-history-view" disabled={!entry.top_profile} onClick={() => setData({ ...entry, jobs: [], total: 0, has_next: false })}>
                  Lihat hasil
                </button>
              </article>
            ))}
          </div> : <p className="matching-history-empty">Belum ada riwayat. Unggah transkrip untuk menyimpan hasil pencocokan.</p>}
        </section>
      </section>}
      {!adminLoggedIn && data && <Results data={data} reset={resetPreview}/> }
      {!adminLoggedIn && !userLoggedIn && <><InfoPage type="cara-kerja" /><InfoPage type="profil" /></>}
    </main>
    {!userLoggedIn && !adminLoggedIn && <footer className="site-footer"><div className="footer-inner"><div className="footer-identity"><img className="footer-logo" src={logo} alt="Program Studi Sistem Informasi" /><p className="footer-subtitle">Prodi Sistem Informasi UPJ</p></div><p className="footer-copy footer-copyright">&copy; 2026 Skillmatch</p><div className="footer-links"><p className="footer-heading">Terhubung</p><div className="footer-socials"><a href="https://www.instagram.com/sif.upj/" target="_blank" rel="noreferrer"><Instagram size={16}/> Instagram</a><a href="https://www.youtube.com/@sisteminformasiupj8380" target="_blank" rel="noreferrer"><Youtube size={16}/> YouTube UPJ</a><a href="https://sif.upj.ac.id/" target="_blank" rel="noreferrer"><ExternalLink size={16}/> SIF UPJ</a></div></div></div></footer>}
    {pdfPreviewOpen && pdfPreviewUrl && <div className="pdf-preview-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && setPdfPreviewOpen(false)}>
      <section className="pdf-preview-modal" role="dialog" aria-modal="true" aria-labelledby="pdf-preview-title">
        <header className="pdf-preview-heading">
          <div><p className="text-xs font-bold tracking-widest text-sky-700">PRATINJAU DOKUMEN</p><h2 id="pdf-preview-title">{file?.name || 'Transkrip PDF'}</h2></div>
          <button type="button" className="admin-modal-close" onClick={() => setPdfPreviewOpen(false)} aria-label="Tutup pratinjau PDF"><X size={19}/></button>
        </header>
        <iframe className="pdf-preview-frame" src={pdfPreviewUrl} title={`Isi PDF ${file?.name || 'transkrip'}`}/>
        <footer className="pdf-preview-footer">
          <a href={pdfPreviewUrl} target="_blank" rel="noreferrer">Buka di tab baru</a>
          <button type="button" className="admin-primary-button" onClick={() => setPdfPreviewOpen(false)}>Tutup</button>
        </footer>
      </section>
    </div>}
    {clearHistoryOpen && <div className="admin-modal-backdrop mapping-confirm-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && !historyLoading && setClearHistoryOpen(false)} onKeyDown={(event) => event.key === 'Escape' && !historyLoading && setClearHistoryOpen(false)}>
      <div className="admin-modal mapping-confirm-modal" role="dialog" aria-modal="true" aria-labelledby="history-clear-title" aria-describedby="history-clear-description">
        <div className="mapping-confirm-header"><div className="mapping-confirm-icon mapping-clear-icon"><Trash2 size={23} aria-hidden="true"/></div><button type="button" className="admin-modal-close" onClick={() => !historyLoading && setClearHistoryOpen(false)} aria-label="Tutup" disabled={historyLoading}><X size={18}/></button></div>
        <p className="admin-card-label mapping-confirm-eyebrow">KONFIRMASI HAPUS</p>
        <h3 id="history-clear-title">Hapus seluruh riwayat?</h3>
        <p id="history-clear-description" className="mapping-confirm-description">Riwayat pencocokan, hasil analisis aktif, dan file transkrip yang tersimpan akan dihapus. Tindakan ini tidak dapat dibatalkan.</p>
        <div className="mapping-confirm-note"><ShieldCheck size={17} aria-hidden="true"/><span>Data akun dan informasi mahasiswa tetap tersimpan.</span></div>
        {historyError && <p className="admin-error" role="alert">{historyError}</p>}
        <div className="mapping-confirm-actions">
          <button type="button" className="admin-cancel-button" onClick={() => { setClearHistoryOpen(false); setHistoryError('') }} disabled={historyLoading}>Batal</button>
          <button type="button" className="admin-primary-button mapping-danger-button" onClick={clearMatchingHistory} disabled={historyLoading}>
            {historyLoading ? <LoaderCircle className="animate-spin" size={16}/> : <Trash2 size={16} aria-hidden="true"/>}
            {historyLoading ? 'Menghapus...' : 'Hapus riwayat'}
          </button>
        </div>
      </div>
    </div>}
    {changePasswordOpen && <StudentPasswordModal
      nim={loginIdentity}
      sessionToken={loginSessionToken}
      onClose={() => setChangePasswordOpen(false)}
      onSessionExpired={handleExpiredStudentSession}
    />}
    {historyMessage && <CenterNotice title="Informasi" message={historyMessage} kind="success" onClose={() => setHistoryMessage('')}/>}
    {loginOpen && <LoginModal role={loginRole} onClose={() => setLoginOpen(false)} onSelectRole={selectLoginRole} onSubmit={submitLogin} message={loginMessage}/>} 
  </div>
}

function AdminDashboard({ activePanel, currentAdminUsername }) {
  const [students, setStudents] = useState([])
  const [studentError, setStudentError] = useState('')
  const cohortYears = [...new Set(students.map((student) => String(student.cohort)).filter(Boolean))].sort((a, b) => Number(b) - Number(a))
  const [graduationYear, setGraduationYear] = useState('')
  const professionPalette = ['#0284c7', '#0f766e', '#7c3aed', '#c2410c', '#db2777', '#4d7c0f', '#b45309', '#0891b2', '#be123c', '#4338ca', '#15803d', '#a21caf']
  const professionNames = [...new Set(students.map((student) => student.profession?.trim()).filter(Boolean))].sort((a, b) => a.localeCompare(b))
  const professionColors = Object.fromEntries(professionNames.map((name, index) => [name, professionPalette[index % professionPalette.length]]))
  useEffect(() => {
    fetch(`${API}/api/admin/students`)
      .then((response) => response.ok ? response.json() : response.json().then((result) => { throw new Error(result.detail || 'Data mahasiswa gagal dimuat.') }))
      .then(setStudents)
      .catch((error) => setStudentError(error.message))
  }, [])
  useEffect(() => {
    if (!cohortYears.length) {
      setGraduationYear('')
      return
    }
    setGraduationYear((current) => cohortYears.includes(current) ? current : cohortYears[0])
  }, [students])
  const selectedStudents = students.filter((student) => String(student.cohort) === graduationYear)
  const graduationTotal = selectedStudents.length
  const uploadedTranscriptTotal = selectedStudents.filter((student) => Boolean(student.transcript_uploaded)).length
  const uploadedTranscriptPercent = graduationTotal
    ? uploadedTranscriptTotal / graduationTotal * 100
    : 0
  const selectedProfessions = Object.entries(selectedStudents.reduce((summary, student) => {
    const name = student.profession?.trim()
    if (!name) return summary
    summary[name] = (summary[name] || 0) + 1
    return summary
  }, {})).map(([name, total]) => ({
    name,
    total,
    percentage: graduationTotal ? total / graduationTotal * 100 : 0,
    color: professionColors[name] || professionPalette[0],
  }))
  return <section className="admin-dashboard animate-in">
    {activePanel === 'dashboard' && <div className="admin-heading">
      <div><p className="admin-eyebrow">SKILLMATCH · ADMINISTRATOR</p><h1>Dashboard</h1><p>Pusat kendali data akademik dan pemetaan karier mahasiswa.</p></div>
    </div>}
    {activePanel === 'dashboard' && <div className="admin-overview">
      <article className="admin-stat-card">
        <div className="admin-stat-heading">
          <p>Total Lulusan Angkatan {graduationYear}</p>
          <label className="admin-year-select">
            <span className="sr-only">Pilih tahun angkatan</span>
            <select value={graduationYear} onChange={(event) => setGraduationYear(event.target.value)} aria-label="Pilih tahun angkatan">
              {cohortYears.map((year) => <option key={year} value={year}>{year}</option>)}
            </select>
            <ChevronDown size={16} aria-hidden="true" />
          </label>
        </div>
        <strong>{graduationTotal}</strong>
        <span className={graduationTotal ? '' : 'admin-stat-muted'}>{graduationTotal ? 'Berdasarkan data mahasiswa' : 'Belum ada data mahasiswa'}</span>
      </article>
      <article className="admin-stat-card admin-upload-stat-card">
        <p>Transkrip Terunggah Angkatan {graduationYear}</p>
        <strong className="admin-upload-stat-value">{uploadedTranscriptTotal} / {graduationTotal}</strong>
        <span className={graduationTotal ? '' : 'admin-stat-muted'}>{uploadedTranscriptPercent.toLocaleString('id-ID', { maximumFractionDigits: 1 })}% mahasiswa sudah mengunggah transkrip</span>
        <div className="admin-upload-progress" role="progressbar" aria-label="Persentase mahasiswa yang sudah mengunggah transkrip" aria-valuemin={0} aria-valuemax={100} aria-valuenow={uploadedTranscriptPercent}>
          <div style={{ width: `${uploadedTranscriptPercent}%` }} />
        </div>
      </article>
      <article className="admin-chart-card admin-profession-card">
        <div><p className="admin-card-label">REKAPITULASI PROFESI</p><h2>Profesi yang cocok untuk angkatan {graduationYear}</h2></div>
        {selectedProfessions.length ? <div className="profession-chart" aria-label={`Persebaran profesi angkatan ${graduationYear}`}>{selectedProfessions.map((profession) => <div className="profession-row" key={profession.name}><div className="profession-row-heading"><span><i className="profession-color-dot" style={{ backgroundColor: profession.color }} aria-hidden="true"/>{profession.name}</span><strong style={{ color: profession.color }}>{profession.total} mahasiswa · {profession.percentage.toLocaleString('id-ID', { maximumFractionDigits: 1 })}%</strong></div><div className="profession-track" role="progressbar" aria-label={`Mahasiswa pada profesi ${profession.name}`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={profession.percentage}><div className="profession-bar" style={{ width: `${profession.percentage}%`, background: profession.color }}/></div></div>)}</div> : <p className="profession-empty">Rekapitulasi profesi untuk angkatan {graduationYear} belum tersedia.</p>}
      </article>
    </div>}
    {activePanel === 'master-data' && <DataManagementPanel type="master-data" />}
    {activePanel === 'mahasiswa' && studentError && <p className="admin-error">{studentError}</p>}
    {activePanel === 'mahasiswa' && <DataManagementPanel type="mahasiswa" onItemsChange={setStudents} cohortOptions={cohortYears} />}
    {activePanel === 'akun' && <AccountManagementPanel currentAdminUsername={currentAdminUsername} />}
    {activePanel === 'pemetaan' && <ProfessionCourseMapping />}
  </section>
}

function AccountManagementPanel({ currentAdminUsername }) {
  const [accounts, setAccounts] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [searchQuery, setSearchQuery] = useState('')
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(10)
  const [formOpen, setFormOpen] = useState(false)
  const [editingAccount, setEditingAccount] = useState(null)
  const [accountForm, setAccountForm] = useState({ username: '', password: '' })
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)
  const [deletingId, setDeletingId] = useState(null)
  const [deleteTarget, setDeleteTarget] = useState(null)

  useEffect(() => {
    let cancelled = false
    fetch(`${API}/api/admin/accounts`)
      .then(async (response) => {
        const result = await response.json().catch(() => null)
        if (!response.ok) throw new Error(result?.detail || 'Daftar akun gagal dimuat.')
        return result
      })
      .then((result) => {
        if (!cancelled) setAccounts(result)
      })
      .catch((requestError) => {
        if (!cancelled) setError(requestError instanceof TypeError ? 'Tidak dapat terhubung ke backend. Pastikan server API berjalan.' : requestError.message)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => { cancelled = true }
  }, [])

  function openCreateForm() {
    setEditingAccount(null)
    setAccountForm({ username: '', password: '' })
    setFormError('')
    setFormOpen(true)
  }

  function openEditForm(account) {
    setEditingAccount(account)
    setAccountForm({ username: account.username, password: '' })
    setFormError('')
    setFormOpen(true)
  }

  async function submitAccount(event) {
    event.preventDefault()
    setSaving(true)
    setFormError('')
    const values = {}
    if (!editingAccount || editingAccount.role === 'admin') {
      const username = accountForm.username.trim()
      if (!editingAccount || username !== editingAccount.username) values.username = username
    }
    if (accountForm.password) values.password = accountForm.password
    if (editingAccount && !Object.keys(values).length) {
      setFormError('Masukkan perubahan username atau password baru.')
      setSaving(false)
      return
    }

    try {
      const response = await fetch(
        editingAccount ? `${API}/api/admin/accounts/${editingAccount.id}` : `${API}/api/admin/accounts`,
        {
          method: editingAccount ? 'PUT' : 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(values),
        },
      )
      const result = response.status === 204 ? null : await response.json().catch(() => null)
      if (!response.ok) throw new Error(result?.detail || 'Perubahan akun gagal disimpan.')
      if (editingAccount) {
        setAccounts((current) => current.map((account) => account.id === result.id ? result : account))
        setMessage(editingAccount.role === 'mahasiswa' ? 'Password mahasiswa berhasil diatur ulang.' : 'Akun admin berhasil diperbarui.')
      } else {
        setAccounts((current) => [result, ...current])
        setMessage('Akun admin berhasil ditambahkan.')
      }
      setError('')
      setFormOpen(false)
    } catch (requestError) {
      setFormError(requestError instanceof TypeError ? 'Tidak dapat terhubung ke backend. Periksa koneksi server lalu coba lagi.' : requestError.message)
    } finally {
      setSaving(false)
    }
  }

  function deleteAdminAccount(account) {
    if (account.username === currentAdminUsername || adminCount <= 1) return
    setError('')
    setMessage('')
    setDeleteTarget(account)
  }

  async function confirmDeleteAdminAccount() {
    if (!deleteTarget) return
    const account = deleteTarget
    setDeletingId(account.id)
    setError('')
    setMessage('')
    try {
      const response = await fetch(`${API}/api/admin/accounts/${account.id}`, { method: 'DELETE' })
      const result = response.status === 204 ? null : await response.json().catch(() => null)
      if (!response.ok) throw new Error(result?.detail || 'Akun gagal dihapus.')
      setAccounts((current) => current.filter((item) => item.id !== account.id))
      setDeleteTarget(null)
      setMessage(`Akun admin ${account.username} berhasil dihapus.`)
    } catch (requestError) {
      setDeleteTarget(null)
      setError(requestError instanceof TypeError ? 'Tidak dapat terhubung ke backend. Periksa koneksi server lalu coba lagi.' : requestError.message)
    } finally {
      setDeletingId(null)
    }
  }

  const adminCount = accounts.filter((account) => account.role === 'admin').length
  const normalizedQuery = searchQuery.trim().toLowerCase()
  const filteredAccounts = accounts.filter((account) => [
    account.username,
    account.role,
    account.student_name,
    account.student_nim,
  ].filter(Boolean).join(' ').toLowerCase().includes(normalizedQuery))
  const totalPages = Math.max(1, Math.ceil(filteredAccounts.length / pageSize))
  const visibleAccounts = filteredAccounts.slice((page - 1) * pageSize, page * pageSize)

  useEffect(() => {
    if (page > totalPages) setPage(totalPages)
  }, [page, totalPages])

  return <section className="admin-crud">
    <div className="admin-crud-heading">
      <div><p className="admin-card-label">PENGGUNA</p><h2>Kelola Akun User</h2><p>Kelola akses admin dan bantu mahasiswa mengatur ulang password.</p></div>
      <div className="admin-table-actions admin-table-actions-search">
        <div className="admin-search admin-search-inline"><Search className="admin-search-icon" size={16} aria-hidden="true"/><input type="search" value={searchQuery} onChange={(event) => { setSearchQuery(event.target.value); setPage(1) }} placeholder="Cari akun..." aria-label="Cari username, nama, atau NIM"/></div>
        <button type="button" className="admin-primary-button" onClick={openCreateForm}><Plus size={16}/>Tambah akun admin</button>
      </div>
    </div>
    <div className="account-management-note"><ShieldCheck size={18} aria-hidden="true"/><p>Akun mahasiswa terhubung dengan NIM dan dikelola melalui fitur <strong>Kelola Data Mahasiswa</strong>. Dari halaman ini, admin dapat mengatur ulang password mahasiswa.</p></div>
    <div className="admin-table-card account-table-card">
      <div className="admin-table-heading"><h3>Daftar akun</h3><span>{filteredAccounts.length} akun</span></div>
      {loading ? <p className="admin-empty">Memuat daftar akun...</p> : filteredAccounts.length === 0 ? <p className="admin-empty">{accounts.length ? 'Akun tidak ditemukan.' : 'Belum ada akun.'}</p> : <>
        <div className="admin-table-wrap">
          <table>
            <thead><tr><th>Username</th><th>Peran</th><th>Data mahasiswa</th><th>Aksi</th></tr></thead>
            <tbody>{visibleAccounts.map((account) => {
              const isCurrentAdmin = account.role === 'admin' && account.username === currentAdminUsername
              const cannotDelete = isCurrentAdmin || adminCount <= 1
              return <tr key={account.id}>
                <td><strong>{account.username}</strong>{isCurrentAdmin && <span className="account-current-label">Sesi ini</span>}</td>
                <td><span className={`account-role-badge ${account.role === 'admin' ? 'is-admin' : 'is-student'}`}>{account.role === 'admin' ? 'Admin' : 'Mahasiswa'}</span></td>
                <td>{account.role === 'mahasiswa' ? <>{account.student_name || 'Mahasiswa'}{account.student_nim && <span className="account-student-nim">{account.student_nim}</span>}</> : '—'}</td>
                <td><div className="admin-row-actions account-row-actions">
                  <button type="button" className="account-edit-action" onClick={() => openEditForm(account)} aria-label={account.role === 'mahasiswa' ? `Atur ulang password ${account.username}` : `Ubah akun ${account.username}`} title={account.role === 'mahasiswa' ? 'Atur ulang password' : 'Ubah akun'}><Pencil size={16}/></button>
                  {account.role === 'admin' && <button type="button" onClick={() => deleteAdminAccount(account)} disabled={cannotDelete || deletingId === account.id} aria-label={`Hapus akun ${account.username}`} title={isCurrentAdmin ? 'Akun yang sedang digunakan tidak dapat dihapus' : adminCount <= 1 ? 'Admin terakhir tidak dapat dihapus' : 'Hapus akun'}><Trash2 size={16}/></button>}
                </div></td>
              </tr>
            })}</tbody>
          </table>
        </div>
        <div className="admin-pagination">
          <label>Baris per halaman<select value={pageSize} onChange={(event) => { setPageSize(Number(event.target.value)); setPage(1) }}>{[10, 25, 50, 100].map((option) => <option key={option} value={option}>{option}</option>)}</select></label>
          <div><button type="button" disabled={page === 1} onClick={() => setPage((current) => current - 1)}>Sebelumnya</button><strong>Halaman {page} dari {totalPages}</strong><button type="button" disabled={page >= totalPages} onClick={() => setPage((current) => current + 1)}>Berikutnya</button></div>
        </div>
      </>}
    </div>

    {formOpen && <div className="admin-modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && !saving && setFormOpen(false)}>
      <div className="admin-modal account-form-modal" role="dialog" aria-modal="true" aria-labelledby="account-form-title">
        <div className="admin-modal-heading"><div><p className="admin-card-label">{editingAccount ? 'PENGATURAN AKUN' : 'AKUN ADMIN'}</p><h2 id="account-form-title">{!editingAccount ? 'Tambah akun admin' : editingAccount.role === 'mahasiswa' ? 'Atur ulang password' : 'Ubah akun admin'}</h2></div><button type="button" className="admin-modal-close" onClick={() => setFormOpen(false)} disabled={saving} aria-label="Tutup"><X size={18}/></button></div>
        <form onSubmit={submitAccount}>
          {editingAccount?.role === 'mahasiswa' ? <div className="account-username-readonly"><span>Username mahasiswa</span><strong>{editingAccount.username}</strong><small>Username mengikuti NIM dan hanya dapat diubah melalui Kelola Data Mahasiswa.</small></div> : <label>Username<input type="text" value={accountForm.username} onChange={(event) => setAccountForm((current) => ({ ...current, username: event.target.value }))} autoComplete="username" minLength={3} maxLength={50} required disabled={editingAccount?.username === currentAdminUsername}/></label>}
          <label>Password{editingAccount?.role === 'admin' ? ' baru (opsional)' : ' awal'}<input type="password" value={accountForm.password} onChange={(event) => setAccountForm((current) => ({ ...current, password: event.target.value }))} autoComplete="new-password" minLength={8} maxLength={72} required={!editingAccount || editingAccount.role === 'mahasiswa'} placeholder={editingAccount ? 'Minimal 8 karakter' : 'Buat password minimal 8 karakter'}/><small className="account-password-hint">Password minimal 8 karakter, maksimum 72 byte UTF-8.</small></label>
          {formError && <p className="admin-error" role="alert">{formError}</p>}
          <div className="admin-form-actions"><button type="button" className="admin-cancel-button" onClick={() => setFormOpen(false)} disabled={saving}>Batal</button><button type="submit" className="admin-primary-button" disabled={saving}>{saving ? 'Menyimpan...' : editingAccount?.role === 'mahasiswa' ? 'Atur ulang password' : editingAccount ? 'Simpan perubahan' : 'Tambah akun'}</button></div>
        </form>
      </div>
    </div>}
    {deleteTarget && <CenterConfirmModal
      title={`Hapus akun admin "${deleteTarget.username}"?`}
      message="Akun ini akan dihapus dan tidak dapat digunakan untuk login."
      confirmLabel="Hapus akun"
      pending={deletingId === deleteTarget.id}
      onCancel={() => !deletingId && setDeleteTarget(null)}
      onConfirm={confirmDeleteAdminAccount}
    />}
    {error && <CenterNotice title="Terjadi kesalahan" message={error} kind="error" onClose={() => setError('')}/>}
    {message && <CenterNotice title="Informasi" message={message} kind="success" onClose={() => setMessage('')}/>}
  </section>
}

function ProfessionCourseMapping() {
  const [mapping, setMapping] = useState([])
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [clearing, setClearing] = useState(false)
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(10)
  const [mappingSearchQuery, setMappingSearchQuery] = useState('')
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [confirmGenerate, setConfirmGenerate] = useState(false)
  const [confirmClear, setConfirmClear] = useState(false)
  const [selectedMappingGroup, setSelectedMappingGroup] = useState(null)
  const [detailSearchQuery, setDetailSearchQuery] = useState('')
  const [detailPage, setDetailPage] = useState(1)
  const [detailPageSize, setDetailPageSize] = useState(10)

  useEffect(() => {
    fetch(`${API}/api/admin/mapping`)
      .then(async (response) => {
        if (!response.ok) throw new Error('Data pemetaan gagal dimuat.')
        setMapping(await response.json())
      })
      .catch((requestError) => setError(requestError.message))
      .finally(() => setLoading(false))
  }, [])

  async function generateMapping() {
    setConfirmGenerate(false)
    setGenerating(true)
    setError('')
    setSuccess('')
    try {
      const response = await fetch(`${API}/api/admin/mapping/generate`, { method: 'POST' })
      const result = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(result.detail || `Pemetaan gagal dibuat (HTTP ${response.status}).`)
      const mappingResponse = await fetch(`${API}/api/admin/mapping`)
      if (!mappingResponse.ok) throw new Error(`Hasil pemetaan gagal dimuat (HTTP ${mappingResponse.status}).`)
      setMapping(await mappingResponse.json())
      setSuccess(`Pemetaan berhasil dibuat: ${result.imported} relasi tersimpan dari ${result.pairs} pasangan profesi-mata kuliah.`)
    } catch (requestError) {
      setError(requestError instanceof TypeError ? 'Tidak dapat terhubung ke backend. Pastikan server API berjalan, lalu coba lagi.' : requestError.message)
    } finally {
      setGenerating(false)
    }
  }

  async function clearMapping() {
    setConfirmClear(false)
    setClearing(true)
    setError('')
    setSuccess('')
    try {
      const response = await fetch(`${API}/api/admin/mapping`, { method: 'DELETE' })
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail || 'Hasil pemetaan gagal dihapus.')
      setMapping([])
      setPage(1)
      setSuccess(`Hasil pemetaan berhasil dihapus: ${result.deleted} baris.`)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setClearing(false)
    }
  }

  const mappingGroups = Array.from(mapping.reduce((groups, item) => {
    const key = `${item.kode_okupasi}\u0000${item.nama_okupasi}`
    if (!groups.has(key)) {
      groups.set(key, {
        code: item.kode_okupasi,
        name: item.nama_okupasi,
        rows: [],
      })
    }
    groups.get(key).rows.push(item)
    return groups
  }, new Map()).values())
  const normalizedMappingQuery = mappingSearchQuery.trim().toLowerCase()
  const filteredGroups = mappingGroups.filter((group) => (
    `${group.name} ${group.code}`.toLowerCase().includes(normalizedMappingQuery)
  ))
  const totalPages = Math.max(1, Math.ceil(filteredGroups.length / pageSize))
  const visibleGroups = filteredGroups.slice((page - 1) * pageSize, page * pageSize)
  const detailRows = selectedMappingGroup?.rows || []
  const detailPairs = Array.from(detailRows.reduce((pairs, item) => {
    const key = `${item.kode_cpl}\u0000${item.kode_unit_skkni}`
    if (!pairs.has(key)) {
      pairs.set(key, {
        kode_cpl: item.kode_cpl,
        kode_unit_skkni: item.kode_unit_skkni,
        courses: [],
      })
    }
    const pair = pairs.get(key)
    const course = pair.courses.find((entry) => entry.kode_mk === item.kode_mk)
    if (course) {
      course.similarity_score = Math.max(
        Number(course.similarity_score),
        Number(item.similarity_score),
      )
    } else {
      pair.courses.push({
        kode_mk: item.kode_mk,
        nama_mk: item.nama_mk,
        similarity_score: item.similarity_score,
      })
    }
    return pairs
  }, new Map()).values())
  const normalizedDetailQuery = detailSearchQuery.trim().toLowerCase()
  const filteredDetailRows = detailPairs.filter((pair) => (
    `${pair.kode_cpl} ${pair.kode_unit_skkni} ${pair.courses.map((course) => (
      `${course.kode_mk} ${course.nama_mk} ${course.similarity_score}`
    )).join(' ')}`
      .toLowerCase()
      .includes(normalizedDetailQuery)
  ))
  const detailTotalPages = Math.max(1, Math.ceil(filteredDetailRows.length / detailPageSize))
  const visibleDetailRows = filteredDetailRows.slice(
    (detailPage - 1) * detailPageSize,
    detailPage * detailPageSize,
  )

  useEffect(() => {
    if (page > totalPages) setPage(totalPages)
  }, [filteredGroups.length, page, totalPages])

  useEffect(() => {
    setPage(1)
  }, [mappingSearchQuery])

  return <section className="admin-crud">
    <div className="admin-crud-heading"><div><p className="admin-card-label">PEMETAAN PROFESI</p><h2>Pemetaan Profesi dan Mata Kuliah</h2><p>Generate hubungan profesi dengan mata kuliah menggunakan TF-IDF dan cosine similarity dari data database.</p></div><div className="admin-table-actions admin-table-actions-search"><div className="admin-search admin-search-inline"><Search className="admin-search-icon" size={16} aria-hidden="true"/><input type="search" value={mappingSearchQuery} onChange={(event) => setMappingSearchQuery(event.target.value)} placeholder="Cari profesi..." aria-label="Cari profesi atau kode okupasi"/></div><button className="admin-secondary-button" onClick={() => setConfirmClear(true)} disabled={loading || clearing}><Trash2 size={16}/> {clearing ? 'Menghapus...' : 'Hapus Pemetaan'}</button><button className="admin-secondary-button" onClick={() => setConfirmGenerate(true)} disabled={loading || generating}><SlidersHorizontal size={17}/> {generating ? 'Memproses...' : 'Generate Pemetaan'}</button></div></div>
    <div className="admin-table-card mapping-table-card">{loading ? <p className="admin-empty">Memuat data pemetaan...</p> : !mapping.length ? <p className="admin-empty">Klik Generate Pemetaan untuk menampilkan hasil.</p> : !filteredGroups.length ? <p className="admin-empty">Profesi atau kode okupasi tidak ditemukan.</p> : <><div className="admin-table-wrap mapping-summary-wrap"><table className="mapping-summary-table"><thead><tr><th>Profesi</th><th>Kode Okupasi</th><th>Aksi</th></tr></thead><tbody>{visibleGroups.map((group) => <tr key={`${group.code}-${group.name}`}><td><strong>{group.name}</strong></td><td><strong>{group.code}</strong></td><td><button type="button" className="mapping-detail-button" onClick={() => { setSelectedMappingGroup(group); setDetailSearchQuery(''); setDetailPage(1) }} aria-label={`Lihat detail pemetaan ${group.name}`}><Eye size={16} aria-hidden="true"/>Lihat detail</button></td></tr>)}</tbody></table></div><div className="admin-pagination"><label>Profesi per halaman<select value={pageSize} onChange={(event) => { setPageSize(Number(event.target.value)); setPage(1) }}>{[10, 25, 50, 100].map((option) => <option key={option} value={option}>{option}</option>)}</select></label><div><button type="button" disabled={page === 1} onClick={() => setPage((current) => current - 1)}>Sebelumnya</button><strong>Halaman {page} dari {totalPages}</strong><button type="button" disabled={page >= totalPages} onClick={() => setPage((current) => current + 1)}>Berikutnya</button></div></div></>}</div>
    {selectedMappingGroup && <div className="admin-modal-backdrop mapping-details-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && setSelectedMappingGroup(null)} onKeyDown={(event) => event.key === 'Escape' && setSelectedMappingGroup(null)}>
      <div className="admin-modal mapping-details-modal" role="dialog" aria-modal="true" aria-labelledby="mapping-details-title" aria-describedby="mapping-details-description">
        <div className="mapping-details-heading"><div><p className="admin-card-label">DETAIL PEMETAAN</p><h2 id="mapping-details-title">{selectedMappingGroup.name}</h2><div id="mapping-details-description" className="mapping-details-meta"><span className="mapping-details-code">{selectedMappingGroup.code}</span><span>{detailPairs.length} relasi CPL-SKKNI</span></div></div><button type="button" className="admin-modal-close" onClick={() => setSelectedMappingGroup(null)} aria-label="Tutup detail pemetaan"><X size={18}/></button></div>
        <div className="mapping-detail-controls"><span>{filteredDetailRows.length} data ditemukan</span><div className="admin-search admin-search-inline"><Search className="admin-search-icon" size={16} aria-hidden="true"/><input type="search" value={detailSearchQuery} onChange={(event) => { setDetailSearchQuery(event.target.value); setDetailPage(1) }} placeholder="Cari rincian..." aria-label="Cari rincian pemetaan"/></div></div>
        {filteredDetailRows.length ? <><div className="mapping-detail-table-wrap"><table className="mapping-detail-table"><thead><tr><th>Kode CPL</th><th>Kode Unit SKKNI</th><th>Mata Kuliah Terkait</th><th>Skor similarity</th></tr></thead><tbody>{visibleDetailRows.map((pair) => <tr key={`${pair.kode_cpl}-${pair.kode_unit_skkni}`}><td><strong>{pair.kode_cpl}</strong></td><td>{pair.kode_unit_skkni}</td><td>{pair.courses.map((course) => <div key={course.kode_mk}><strong>{course.kode_mk}</strong> {course.nama_mk}</div>)}</td><td>{pair.courses.map((course) => <div key={course.kode_mk}>{Number(course.similarity_score).toFixed(4)}</div>)}</td></tr>)}</tbody></table></div><div className="admin-pagination"><label>Relasi per halaman<select value={detailPageSize} onChange={(event) => { setDetailPageSize(Number(event.target.value)); setDetailPage(1) }}>{[10, 25, 50].map((option) => <option key={option} value={option}>{option}</option>)}</select></label><div><button type="button" disabled={detailPage === 1} onClick={() => setDetailPage((current) => current - 1)}>Sebelumnya</button><strong>Halaman {detailPage} dari {detailTotalPages}</strong><button type="button" disabled={detailPage >= detailTotalPages} onClick={() => setDetailPage((current) => current + 1)}>Berikutnya</button></div></div></> : <p className="admin-empty">Rincian tidak ditemukan.</p>}
      </div>
    </div>}
    {confirmGenerate && <div className="admin-modal-backdrop mapping-confirm-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && setConfirmGenerate(false)} onKeyDown={(event) => event.key === 'Escape' && setConfirmGenerate(false)}>
      <div className="admin-modal mapping-confirm-modal" role="dialog" aria-modal="true" aria-labelledby="mapping-confirm-title" aria-describedby="mapping-confirm-description">
        <div className="mapping-confirm-header"><div className="mapping-confirm-icon"><AlertTriangle size={25} aria-hidden="true"/></div><button type="button" className="admin-modal-close" onClick={() => setConfirmGenerate(false)} aria-label="Tutup"><X size={18}/></button></div>
        <p className="admin-card-label mapping-confirm-eyebrow">KONFIRMASI GENERATE</p>
        <h3 id="mapping-confirm-title">Generate ulang pemetaan?</h3>
        <p id="mapping-confirm-description" className="mapping-confirm-description">Seluruh hasil pemetaan yang tersimpan akan diganti dengan hasil terbaru berdasarkan data master.</p>
        <div className="mapping-confirm-note"><ShieldCheck size={17} aria-hidden="true"/><span>Data master mata kuliah, CPL, SKKNI, dan profesi tetap aman.</span></div>
        <div className="mapping-confirm-actions"><button type="button" className="admin-cancel-button" autoFocus onClick={() => setConfirmGenerate(false)}>Batal</button><button type="button" className="admin-primary-button" disabled={generating} onClick={generateMapping}><SlidersHorizontal size={16} aria-hidden="true"/>Generate sekarang</button></div>
      </div>
    </div>}
    {confirmClear && <div className="admin-modal-backdrop mapping-confirm-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && setConfirmClear(false)} onKeyDown={(event) => event.key === 'Escape' && setConfirmClear(false)}>
      <div className="admin-modal mapping-confirm-modal" role="dialog" aria-modal="true" aria-labelledby="mapping-clear-title" aria-describedby="mapping-clear-description">
        <div className="mapping-confirm-header"><div className="mapping-confirm-icon mapping-clear-icon"><Trash2 size={23} aria-hidden="true"/></div><button type="button" className="admin-modal-close" onClick={() => setConfirmClear(false)} aria-label="Tutup"><X size={18}/></button></div>
        <p className="admin-card-label mapping-confirm-eyebrow">KONFIRMASI HAPUS</p>
        <h3 id="mapping-clear-title">Hapus seluruh pemetaan?</h3>
        <p id="mapping-clear-description" className="mapping-confirm-description">Semua hasil pemetaan yang tersimpan akan dihapus. Tindakan ini tidak dapat dibatalkan.</p>
        <div className="mapping-confirm-note"><ShieldCheck size={17} aria-hidden="true"/><span>Data master mata kuliah, CPL, SKKNI, dan profesi tetap aman.</span></div>
        <div className="mapping-confirm-actions"><button type="button" className="admin-cancel-button" autoFocus onClick={() => setConfirmClear(false)}>Batal</button><button type="button" className="admin-primary-button mapping-danger-button" disabled={clearing} onClick={clearMapping}><Trash2 size={16} aria-hidden="true"/>Hapus pemetaan</button></div>
      </div>
    </div>}
    {error && <CenterNotice title="Terjadi kesalahan" message={error} kind="error" onClose={() => setError('')}/>}
    {success && <CenterNotice title="Informasi" message={success} kind="success" onClose={() => setSuccess('')}/>}
  </section>
}

function DataManagementPanel({ type, onItemsChange, cohortOptions = [] }) {
  const [selectedType, setSelectedType] = useState('mata-kuliah')
  const currentType = type === 'master-data' ? selectedType : type
  const configurations = {
    mahasiswa: { endpoint: 'students', title: 'Kelola Data Mahasiswa', description: 'Kelola data mahasiswa yang menggunakan sistem.', fields: [{ key: 'nim', label: 'NIM', placeholder: 'Contoh: 2023081046' }, { key: 'name', label: 'Nama', placeholder: 'Contoh: Nama mahasiswa' }, { key: 'cohort', label: 'Angkatan', type: 'select', options: cohortOptions }] },
    'mata-kuliah': { endpoint: 'courses', title: 'Mata Kuliah', description: 'Kelola mata kuliah dan hubungkan dengan satu atau beberapa CPL.', fields: [{ key: 'code', label: 'Kode MK', placeholder: 'Contoh: SIF-301' }, { key: 'name', label: 'Nama MK', placeholder: 'Contoh: Pemrograman Web' }, { key: 'cpl_codes', label: 'Kode CPL', type: 'multi-checkbox' }] },
    cpl: { endpoint: 'cpl', title: 'CPL', description: 'Kelola capaian pembelajaran lulusan dan referensinya.', fields: [{ key: 'code', label: 'Kode CPL', placeholder: 'Contoh: CPL-03' }, { key: 'description', label: 'Deskripsi CPL', placeholder: 'Deskripsi capaian pembelajaran' }, { key: 'reference', label: 'Referensi', placeholder: 'Contoh: Kurikulum SIF 2023' }] },
    skkni: { endpoint: 'skkni', title: 'SKKNI', description: 'Kelola unit kompetensi SKKNI yang digunakan dalam pemetaan.', fields: [{ key: 'code', label: 'Kode unit SKKNI', placeholder: 'Contoh: J.620100.004.02' }, { key: 'title', label: 'Judul unit', placeholder: 'Contoh: Merancang Basis Data' }, { key: 'description', label: 'Deskripsi SKKNI', placeholder: 'Deskripsi unit kompetensi', optional: true }, { key: 'status_uk', label: 'Status UK', type: 'select', options: ['Berlaku', 'Dicabut', 'Tidak Ada Status'] }] },
    'fungsi-okupasi': { endpoint: 'function-occupations', title: 'Profesi Okupasi', description: 'Kelola profesi okupasi beserta satu atau beberapa kode unit SKKNI.', fields: [{ key: 'code', label: 'Kode profesi okupasi', placeholder: 'Contoh: TIK.DEV0609' }, { key: 'name', label: 'Nama profesi okupasi', placeholder: 'Contoh: Backend Developer' }, { key: 'skkni_codes', label: 'Kode unit SKKNI', type: 'multi-checkbox' }] },
  }
  const masterDataTypes = ['mata-kuliah', 'cpl', 'skkni', 'fungsi-okupasi']
  const configuration = configurations[currentType]
  const [referenceData, setReferenceData] = useState({ occupations: [], skkni: [], cpl: [] })
  const emptyForm = Object.fromEntries(configuration.fields.map((field) => [field.key, field.type === 'multi-checkbox' ? [] : '']))
  const [items, setItems] = useState([])
  const [form, setForm] = useState(emptyForm)
  const [editingId, setEditingId] = useState(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [importing, setImporting] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const importFileRef = useRef(null)
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(10)
  const [searchQuery, setSearchQuery] = useState('')
  const [cohortFilter, setCohortFilter] = useState('')
  const [formOpen, setFormOpen] = useState(false)
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState(null)
  const [deleteTarget, setDeleteTarget] = useState(null)
  const [studentDetailTarget, setStudentDetailTarget] = useState(null)
  const [studentDetails, setStudentDetails] = useState(null)
  const [detailsLoading, setDetailsLoading] = useState(false)
  const [detailsError, setDetailsError] = useState('')
  const [transcriptSearchQuery, setTranscriptSearchQuery] = useState('')
  const [transcriptPage, setTranscriptPage] = useState(1)
  const [transcriptPageSize, setTranscriptPageSize] = useState(10)
  const transcriptCourses = studentDetails?.transcript?.courses || []
  const normalizedTranscriptQuery = transcriptSearchQuery.trim().toLowerCase()
  const filteredTranscriptCourses = transcriptCourses.filter((course) => (
    `${course.code} ${course.name} ${course.grade}`.toLowerCase().includes(normalizedTranscriptQuery)
  ))
  const transcriptTotalPages = Math.max(1, Math.ceil(filteredTranscriptCourses.length / transcriptPageSize))
  const visibleTranscriptCourses = filteredTranscriptCourses.slice(
    (transcriptPage - 1) * transcriptPageSize,
    transcriptPage * transcriptPageSize,
  )
  const availableCohorts = [...new Set(items.map((item) => String(item.cohort || '')).filter(Boolean))]
    .sort((a, b) => Number(b) - Number(a))
  const filteredItems = items.filter((item) => {
    if (currentType === 'mahasiswa' && cohortFilter && String(item.cohort) !== cohortFilter) return false
    if (!searchQuery.trim()) return true
    const query = searchQuery.trim().toLowerCase()
    return Object.values(item)
      .flatMap((value) => Array.isArray(value) ? value : [value])
      .some((value) => (typeof value === 'string' || typeof value === 'number')
        && String(value).toLowerCase().includes(query))
  })
  const totalPages = Math.max(1, Math.ceil(filteredItems.length / pageSize))
  const visibleItems = filteredItems.slice((page - 1) * pageSize, page * pageSize)

  async function request(url, options) {
    const response = await fetch(`${API}${url}`, options)
    if (!response.ok) {
      const result = await response.json().catch(() => ({}))
      throw new Error(result.detail || 'Permintaan data gagal.')
    }
    return response.status === 204 ? null : response.json()
  }

  async function showStudentDetails(item) {
    setStudentDetailTarget(item)
    setStudentDetails(null)
    setDetailsError('')
    setDetailsLoading(true)
    setTranscriptSearchQuery('')
    setTranscriptPage(1)
    try {
      setStudentDetails(await request(`/api/admin/students/${item.id}/details`))
    } catch (detailError) {
      setDetailsError(detailError.message)
    } finally {
      setDetailsLoading(false)
    }
  }

  function closeStudentDetails() {
    setStudentDetailTarget(null)
    setStudentDetails(null)
    setDetailsError('')
  }

  async function loadItems() {
    setLoading(true)
    setError('')
    try {
      const loadedItems = await request(`/api/admin/${configuration.endpoint}`)
      setItems(loadedItems)
      onItemsChange?.(loadedItems)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadItems()
    setForm(Object.fromEntries(configuration.fields.map((field) => [field.key, field.type === 'multi-checkbox' ? [] : ''])))
    setEditingId(null)
    setPage(1)
    setSearchQuery('')
    setCohortFilter('')
    if (currentType === 'fungsi-okupasi') {
      request('/api/admin/skkni')
        .then((skkni) => setReferenceData((current) => ({ ...current, skkni })))
        .catch((err) => setError(err.message))
    }
    if (currentType === 'mata-kuliah') {
      request('/api/admin/cpl')
        .then((cpl) => setReferenceData((current) => ({ ...current, cpl })))
        .catch((err) => setError(err.message))
    }
  }, [currentType])

  useEffect(() => {
    if (page > totalPages) setPage(totalPages)
  }, [filteredItems.length, page, totalPages])

  useEffect(() => {
    setPage(1)
  }, [searchQuery, cohortFilter])

  function changeForm(event) {
    const nextForm = { ...form, [event.target.name]: event.target.value }
    setForm(nextForm)
  }

  function editItem(item) {
    setEditingId(item.id)
    setForm(Object.fromEntries(configuration.fields.map((field) => [
      field.key,
      field.type === 'multi-checkbox'
        ? (field.key === 'skkni_codes' ? (item.skkni_codes || []) : (item.cpl_codes || []))
        : (item[field.key] || '')
    ])))
    setError('')
    if (currentType === 'mahasiswa' || currentType === 'cpl' || currentType === 'mata-kuliah' || currentType === 'fungsi-okupasi' || currentType === 'skkni') setFormOpen(true)
  }

  function resetForm() {
    setEditingId(null)
    setForm(emptyForm)
    setFormOpen(false)
  }

  function fieldOptions(field) {
    if (currentType === 'fungsi-okupasi' && field.key === 'skkni_codes') return referenceData.skkni.map((item) => item.code)
    if (currentType === 'mata-kuliah' && field.key === 'cpl_codes') return referenceData.cpl.map((item) => item.code)
    return field.options || []
  }

  async function submitForm(event) {
    event.preventDefault()
    if (currentType === 'fungsi-okupasi' && (!form.skkni_codes || form.skkni_codes.length === 0)) {
      setError('Pilih minimal satu kode unit SKKNI.')
      return
    }
    if (currentType === 'mata-kuliah' && (!form.cpl_codes || form.cpl_codes.length === 0)) {
      setError('Pilih minimal satu CPL.')
      return
    }
    setSaving(true)
    setError('')
    try {
      const payload = { ...form }
      if (currentType === 'skkni') payload.description = payload.description?.trim() || null
      const item = await request(editingId ? `/api/admin/${configuration.endpoint}/${editingId}` : `/api/admin/${configuration.endpoint}`, {
        method: editingId ? 'PUT' : 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })
      const nextItems = editingId ? items.map((current) => current.id === item.id ? item : current) : [...items, item]
      setItems(nextItems)
      onItemsChange?.(nextItems)
      resetForm()
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  async function importExcel(event) {
    const file = event.target.files?.[0]
    if (!file) return
    setImporting(true)
    setError('')
    try {
      const formData = new FormData()
      formData.append('file', file)
      const importEndpoint = currentType === 'cpl'
        ? '/api/admin/cpl/import'
        : currentType === 'mata-kuliah'
          ? '/api/admin/courses/import'
          : currentType === 'fungsi-okupasi'
            ? '/api/admin/function-occupations/import'
            : currentType === 'skkni'
              ? '/api/admin/skkni/import'
              : '/api/admin/students/import'
      const response = await fetch(`${API}${importEndpoint}`, {
        method: 'POST',
        body: formData,
      })
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail || 'Import Excel gagal.')
      await loadItems()
      const details = []
      const label = currentType === 'cpl'
        ? 'CPL'
        : currentType === 'mata-kuliah'
          ? 'mata kuliah'
          : currentType === 'fungsi-okupasi'
            ? 'okupasi'
            : currentType === 'skkni'
              ? 'SKKNI'
              : 'mahasiswa'
      if (result.imported) details.push(`${result.imported} ${label} berhasil diimpor`)
      if (result.duplicate) details.push(`${result.duplicate} data duplikat dilewati`)
      if (result.invalid) details.push(`${result.invalid} data tidak valid dilewati`)
      const message = details.length ? details.join('. ') + '.' : 'Tidak ada data baru.'
      setFeedback({
        title: details.length ? 'Import selesai' : 'Tidak ada data baru',
        message,
        kind: details.length ? 'success' : 'info',
      })
    } catch (err) {
      setError(err.message)
    } finally {
      setImporting(false)
      event.target.value = ''
    }
  }

  function removeItem(item) {
    setError('')
    setDeleteTarget(item)
  }

  async function confirmRemoveItem() {
    if (!deleteTarget) return
    const item = deleteTarget
    setDeleting(true)
    setError('')
    try {
      await request(`/api/admin/${configuration.endpoint}/${item.id}`, { method: 'DELETE' })
      const nextItems = items.filter((current) => current.id !== item.id)
      setItems(nextItems)
      onItemsChange?.(nextItems)
      if (editingId === item.id) resetForm()
      setDeleteTarget(null)
      setFeedback({
        title: 'Data berhasil dihapus',
        message: `"${item.name || item.code || item.nim}" berhasil dihapus.`,
        kind: 'success',
      })
    } catch (err) {
      setDeleteTarget(null)
      setError(err.message)
    } finally {
      setDeleting(false)
    }
  }

  return <section className="admin-crud">
    <div className="admin-crud-heading"><div><p className="admin-card-label">MASTER DATA</p><h2>{configuration.title}</h2><p>{configuration.description}</p></div></div>
    {type === 'master-data' && <div className="admin-submenu" role="tablist" aria-label="Jenis master data">{masterDataTypes.map((id) => <button key={id} className={currentType === id ? 'is-active' : ''} onClick={() => { setSelectedType(id); resetForm() }} role="tab" aria-selected={currentType === id}>{configurations[id].title}</button>)}</div>}

    {currentType === 'mahasiswa' ? <>
      <div className="admin-table-card student-table-card">
        <div className="admin-table-heading student-table-heading">
          <h3>Daftar mahasiswa</h3>
          <div className="admin-table-actions admin-table-actions-search">
            <div className="admin-search admin-search-inline"><Search className="admin-search-icon" size={16} aria-hidden="true"/><input type="search" value={searchQuery} onChange={(event) => setSearchQuery(event.target.value)} placeholder="Cari mahasiswa..." aria-label="Cari nama, NIM, atau angkatan"/></div>
            <input ref={importFileRef} type="file" accept=".xlsx" hidden onChange={importExcel}/>
            <button type="button" className="admin-secondary-button" disabled={importing} onClick={() => importFileRef.current?.click()}>{importing ? 'Mengimpor...' : 'Import Excel'}</button>
            <button type="button" className="admin-primary-button" onClick={() => { resetForm(); setFormOpen(true) }}>Tambah data</button>
          </div>
        </div>
        {loading ? <p className="admin-empty">Memuat data...</p> : items.length === 0 ? <p className="admin-empty">Belum ada data.</p> : filteredItems.length === 0 ? <p className="admin-empty">Data tidak ditemukan.</p> : <>
          <div className="admin-table-wrap">
            <table>
              <thead><tr><th>NIM</th><th>Nama</th><th><div className="student-cohort-heading"><span>Angkatan</span><label className="student-cohort-filter-control"><select value={cohortFilter} onChange={(event) => setCohortFilter(event.target.value)} aria-label="Filter berdasarkan angkatan" title={cohortFilter ? `Angkatan ${cohortFilter}` : 'Filter berdasarkan angkatan'}><option value="">Semua angkatan</option>{availableCohorts.map((cohort) => <option key={cohort} value={cohort}>{cohort}</option>)}</select><Filter className={cohortFilter ? 'is-active' : ''} size={15} aria-hidden="true"/></label></div></th><th>Aksi</th></tr></thead>
              <tbody>{visibleItems.map((item) => <tr key={item.id}><td><strong>{item.nim}</strong></td><td>{item.name}</td><td>{item.cohort}</td><td><div className="admin-row-actions"><button type="button" onClick={() => showStudentDetails(item)} aria-label={`Lihat detail ${item.name || item.nim}`} title="Lihat detail"><Eye size={16}/></button><button type="button" onClick={() => editItem(item)} aria-label={`Ubah ${item.name || item.nim}`} title="Ubah"><Pencil size={16}/></button><button type="button" onClick={() => removeItem(item)} aria-label={`Hapus ${item.name || item.nim}`} title="Hapus"><Trash2 size={16}/></button></div></td></tr>)}</tbody>
            </table>
          </div>
          <div className="admin-pagination">
            <label>Baris per halaman<select value={pageSize} onChange={(event) => { setPageSize(Number(event.target.value)); setPage(1) }}>{[10, 25, 50, 100].map((option) => <option key={option} value={option}>{option}</option>)}</select></label>
            <div><button type="button" disabled={page === 1} onClick={() => setPage((current) => current - 1)}>Sebelumnya</button><strong>Halaman {page} dari {totalPages}</strong><button type="button" disabled={page >= totalPages} onClick={() => setPage((current) => current + 1)}>Berikutnya</button></div>
          </div>
        </>}
      </div>

      {formOpen && <div className="admin-modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && resetForm()}><div className="admin-modal" role="dialog" aria-modal="true" aria-labelledby="student-form-title"><div className="admin-modal-heading"><div><p className="admin-card-label">DATA MAHASISWA</p><h2 id="student-form-title">{editingId ? 'Ubah mahasiswa' : 'Tambah mahasiswa'}</h2></div><button type="button" className="admin-modal-close" onClick={resetForm} aria-label="Tutup">&times;</button></div><form onSubmit={submitForm}>{configuration.fields.map((field) => <label key={field.key}>{field.label}{field.type === 'select' ? <select name={field.key} value={form[field.key]} onChange={changeForm} required><option value="">Pilih angkatan</option>{fieldOptions(field).map((option) => <option key={option} value={option}>{option}</option>)}</select> : <input name={field.key} value={form[field.key]} onChange={changeForm} placeholder={field.placeholder} required />}</label>)}<div className="admin-form-actions"><button type="button" className="admin-cancel-button" onClick={resetForm}>Batal</button><button className="admin-primary-button" disabled={saving}>{saving ? 'Menyimpan...' : editingId ? 'Simpan perubahan' : 'Tambah data'}</button></div></form></div></div>}
      {studentDetailTarget && <div className="admin-modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && closeStudentDetails()} onKeyDown={(event) => event.key === 'Escape' && closeStudentDetails()}>
        <div className="admin-modal student-detail-modal" role="dialog" aria-modal="true" aria-labelledby="student-detail-title" aria-describedby="student-detail-subtitle">
          <div className="admin-modal-heading student-detail-heading">
            <div><p className="admin-card-label">RINCIAN MAHASISWA</p><h2 id="student-detail-title">{studentDetailTarget.name}</h2><p id="student-detail-subtitle">{studentDetailTarget.nim} · Angkatan {studentDetailTarget.cohort}</p></div>
            <button type="button" className="admin-modal-close" onClick={closeStudentDetails} aria-label="Tutup"><X size={18}/></button>
          </div>
          {detailsLoading && <div className="student-detail-loading"><LoaderCircle size={20} className="animate-spin"/>Memuat rincian mahasiswa...</div>}
          {detailsError && <p className="admin-error" role="alert">{detailsError}</p>}
          {studentDetails && <>
            <div className="student-detail-summary">
              <section className="student-detail-card">
                <div className="student-detail-card-heading"><span className="student-detail-icon"><FileText size={18}/></span><div><p>Status unggah transkrip</p><h3>{studentDetails.transcript.status === 'processed' ? 'Sudah diproses' : studentDetails.transcript.status === 'uploaded' ? 'Sudah diunggah' : 'Belum diunggah'}</h3></div></div>
                <span className={`student-detail-status is-${studentDetails.transcript.status}`}>{studentDetails.transcript.status === 'processed' ? 'Transkrip tersedia' : studentDetails.transcript.status === 'uploaded' ? 'Menunggu pemrosesan' : 'Belum ada berkas'}</span>
                <p className="student-detail-caption">{studentDetails.transcript.course_count} mata kuliah berhasil diekstrak</p>
              </section>
              <section className="student-detail-card">
                <div className="student-detail-card-heading"><span className="student-detail-icon"><BriefcaseBusiness size={18}/></span><div><p>Profesi paling cocok</p><h3>{studentDetails.top_profession?.name || 'Belum tersedia'}</h3></div></div>
                {studentDetails.top_profession ? <><strong className="student-detail-match">{Number(studentDetails.top_profession.match_percentage).toFixed(2)}<small>% cocok</small></strong><p className="student-detail-caption">Skor WSM {Number(studentDetails.top_profession.score).toFixed(4)}</p></> : <p className="student-detail-caption">Belum ada hasil rekomendasi profesi untuk mahasiswa ini.</p>}
              </section>
            </div>
            <section className="student-detail-courses">
              <div className="student-detail-section-heading"><h3>Rincian transkrip</h3><span>{studentDetails.transcript.course_count} mata kuliah</span></div>
              {studentDetails.transcript.courses.length ? <>
                <div className="student-detail-table-toolbar"><span>{filteredTranscriptCourses.length} data ditemukan</span><div className="admin-search admin-search-inline"><Search className="admin-search-icon" size={16} aria-hidden="true"/><input type="search" value={transcriptSearchQuery} onChange={(event) => { setTranscriptSearchQuery(event.target.value); setTranscriptPage(1) }} placeholder="Cari mata kuliah..." aria-label="Cari kode, nama mata kuliah, atau nilai"/></div></div>
                {filteredTranscriptCourses.length ? <><div className="student-detail-course-table-wrap"><table className="student-detail-course-table"><thead><tr><th>Kode MK</th><th>Mata Kuliah</th><th>Nilai</th></tr></thead><tbody>{visibleTranscriptCourses.map((course) => <tr key={course.code}><td><strong>{course.code}</strong></td><td>{course.name}</td><td><span className="student-detail-grade">{course.grade || '—'}</span></td></tr>)}</tbody></table></div><div className="admin-pagination"><label>Baris per halaman<select value={transcriptPageSize} onChange={(event) => { setTranscriptPageSize(Number(event.target.value)); setTranscriptPage(1) }}>{[10, 25, 50].map((option) => <option key={option} value={option}>{option}</option>)}</select></label><div><button type="button" disabled={transcriptPage === 1} onClick={() => setTranscriptPage((current) => current - 1)}>Sebelumnya</button><strong>Halaman {transcriptPage} dari {transcriptTotalPages}</strong><button type="button" disabled={transcriptPage >= transcriptTotalPages} onClick={() => setTranscriptPage((current) => current + 1)}>Berikutnya</button></div></div></> : <p className="student-detail-empty">Mata kuliah tidak ditemukan.</p>}
              </> : <p className="student-detail-empty">Belum ada rincian mata kuliah hasil ekstraksi.</p>}
            </section>
          </>}
        </div>
      </div>}
    </> : <div className={(currentType === 'cpl' || currentType === 'mata-kuliah' || currentType === 'fungsi-okupasi' || currentType === 'skkni') ? 'admin-crud-grid admin-crud-grid-list-only' : 'admin-crud-grid'}>
      {(currentType !== 'cpl' && currentType !== 'mata-kuliah' && currentType !== 'fungsi-okupasi' && currentType !== 'skkni') && <form className="admin-form-card" onSubmit={submitForm}><h3>{editingId ? 'Ubah data' : 'Tambah data'}</h3>{configuration.fields.map((field) => <label key={field.key}>{field.label}{field.type === 'multi-checkbox' ? <div className="admin-multi-options">{fieldOptions(field).map((option) => <label key={option} className="admin-checkbox-option"><input type="checkbox" checked={(form[field.key] || []).includes(option)} onChange={(event) => setForm((current) => ({ ...current, [field.key]: event.target.checked ? [...(current[field.key] || []), option] : (current[field.key] || []).filter((code) => code !== option) }))}/><span>{option}</span></label>)}</div> : field.type === 'select' || field.type === 'reference-select' ? <select name={field.key} value={form[field.key]} onChange={changeForm} required><option value="">Pilih {field.label.toLowerCase()}</option>{fieldOptions(field).map((option) => <option key={option} value={option}>{option}</option>)}</select> : <input name={field.key} value={form[field.key]} onChange={changeForm} placeholder={field.placeholder} readOnly={field.type === 'derived'} required />}</label>)}<div className="admin-form-actions"><button className="admin-primary-button" disabled={saving}>{saving ? 'Menyimpan...' : editingId ? 'Simpan perubahan' : 'Tambah data'}</button>{editingId && <button type="button" className="admin-cancel-button" onClick={resetForm}>Batal</button>}</div></form>}
      <div className="admin-table-card">
        <div className="admin-table-heading">
          <h3>Daftar data</h3>
          <div className="admin-table-actions admin-table-actions-search">
            <div className="admin-search admin-search-inline"><Search className="admin-search-icon" size={16} aria-hidden="true"/><input type="search" value={searchQuery} onChange={(event) => setSearchQuery(event.target.value)} placeholder="Cari data..." aria-label={`Cari ${configuration.title}`}/></div>
            {currentType === 'cpl' && <>
              <input ref={importFileRef} type="file" accept=".xlsx" hidden onChange={importExcel}/>
              <button type="button" className="admin-secondary-button" disabled={importing} onClick={() => importFileRef.current?.click()}>{importing ? 'Mengimpor...' : 'Import Excel CPL'}</button>
              <button type="button" className="admin-primary-button" onClick={() => { resetForm(); setFormOpen(true) }}>Tambah data</button>
            </>}
            {currentType === 'mata-kuliah' && <>
              <input ref={importFileRef} type="file" accept=".xlsx" hidden onChange={importExcel}/>
              <button type="button" className="admin-secondary-button" disabled={importing} onClick={() => importFileRef.current?.click()}>{importing ? 'Mengimpor...' : 'Import Excel MK'}</button>
              <button type="button" className="admin-primary-button" onClick={() => { resetForm(); setFormOpen(true) }}>Tambah data</button>
            </>}
            {currentType === 'fungsi-okupasi' && <>
              <input ref={importFileRef} type="file" accept=".xlsx" hidden onChange={importExcel}/>
              <button type="button" className="admin-secondary-button" disabled={importing} onClick={() => importFileRef.current?.click()}>{importing ? 'Mengimpor...' : 'Import Excel Profesi Okupasi'}</button>
              <button type="button" className="admin-primary-button" onClick={() => { resetForm(); setFormOpen(true) }}>Tambah data</button>
            </>}
            {currentType === 'skkni' && <>
              <input ref={importFileRef} type="file" accept=".xlsx" hidden onChange={importExcel}/>
              <button type="button" className="admin-secondary-button" disabled={importing} onClick={() => importFileRef.current?.click()}>{importing ? 'Mengimpor...' : 'Import Excel SKKNI'}</button>
              <button type="button" className="admin-primary-button" onClick={() => { resetForm(); setFormOpen(true) }}>Tambah data</button>
            </>}
            <span>{filteredItems.length} data</span>
          </div>
        </div>
        {loading ? <p className="admin-empty">Memuat data...</p> : items.length === 0 ? <p className="admin-empty">Belum ada data.</p> : filteredItems.length === 0 ? <p className="admin-empty">Data tidak ditemukan.</p> : <>
          <div className="admin-table-wrap"><table><thead><tr>{configuration.fields.map((field) => <th key={field.key}>{field.label}</th>)}{currentType !== 'okupasi' && <th>Aksi</th>}</tr></thead><tbody>{visibleItems.map((item) => <tr key={item.id}>{configuration.fields.map((field) => <td key={field.key}><strong>{field.type === 'multi-checkbox' || field.type === 'derived-multi' ? ((field.key === 'skkni_codes' ? item.skkni_codes : item.cpl_codes) || []).join(', ') : item[field.key]}</strong></td>)}{currentType !== 'okupasi' && <td><div className="admin-row-actions"><button onClick={() => editItem(item)} aria-label={`Ubah ${item.name || item.code}`}><Pencil size={16}/></button><button onClick={() => removeItem(item)} aria-label={`Hapus ${item.name || item.code}`}><Trash2 size={16}/></button></div></td>}</tr>)}</tbody></table></div>
          <div className="admin-pagination"><label>Baris per halaman<select value={pageSize} onChange={(event) => { setPageSize(Number(event.target.value)); setPage(1) }}>{[10, 25, 50, 100].map((option) => <option key={option} value={option}>{option}</option>)}</select></label><div><button type="button" disabled={page === 1} onClick={() => setPage((current) => current - 1)}>Sebelumnya</button><strong>Halaman {page} dari {totalPages}</strong><button type="button" disabled={page >= totalPages} onClick={() => setPage((current) => current + 1)}>Berikutnya</button></div></div>
        </>}
      </div>
      {currentType === 'cpl' && formOpen && <div className="admin-modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && resetForm()}>
        <div className="admin-modal" role="dialog" aria-modal="true" aria-labelledby="cpl-form-title">
          <div className="admin-modal-heading">
            <div><p className="admin-card-label">DATA CPL</p><h2 id="cpl-form-title">{editingId ? 'Ubah CPL' : 'Tambah CPL'}</h2></div>
            <button type="button" className="admin-modal-close" onClick={resetForm} aria-label="Tutup">&times;</button>
          </div>
          <form onSubmit={submitForm}>
            {configuration.fields.map((field) => <label key={field.key}>{field.label}{
              field.type === 'multi-checkbox'
                ? <div className="admin-multi-options">{fieldOptions(field).map((option) => <label key={option} className="admin-checkbox-option"><input type="checkbox" checked={(form[field.key] || []).includes(option)} onChange={(event) => setForm((current) => ({ ...current, [field.key]: event.target.checked ? [...(current[field.key] || []), option] : (current[field.key] || []).filter((code) => code !== option) }))}/><span>{option}</span></label>)}</div>
                : <input name={field.key} value={form[field.key]} onChange={changeForm} placeholder={field.placeholder} required />
            }</label>)}
            <div className="admin-form-actions">
              <button type="button" className="admin-cancel-button" onClick={resetForm}>Batal</button>
              <button className="admin-primary-button" disabled={saving}>{saving ? 'Menyimpan...' : editingId ? 'Simpan perubahan' : 'Tambah data'}</button>
            </div>
          </form>
        </div>
      </div>}
      {currentType === 'mata-kuliah' && formOpen && <div className="admin-modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && resetForm()}>
        <div className="admin-modal" role="dialog" aria-modal="true" aria-labelledby="course-form-title">
          <div className="admin-modal-heading">
            <div><p className="admin-card-label">DATA MATA KULIAH</p><h2 id="course-form-title">{editingId ? 'Ubah Mata Kuliah' : 'Tambah Mata Kuliah'}</h2></div>
            <button type="button" className="admin-modal-close" onClick={resetForm} aria-label="Tutup">&times;</button>
          </div>
          <form onSubmit={submitForm}>
            {configuration.fields.map((field) => <label key={field.key}>{field.label}{
              field.type === 'multi-checkbox'
                ? <div className="admin-multi-options">{fieldOptions(field).map((option) => <label key={option} className="admin-checkbox-option"><input type="checkbox" checked={(form[field.key] || []).includes(option)} onChange={(event) => setForm((current) => ({ ...current, [field.key]: event.target.checked ? [...(current[field.key] || []), option] : (current[field.key] || []).filter((code) => code !== option) }))}/><span>{option}</span></label>)}</div>
                : <input name={field.key} value={form[field.key]} onChange={changeForm} placeholder={field.placeholder} required />
            }</label>)}
            <div className="admin-form-actions">
              <button type="button" className="admin-cancel-button" onClick={resetForm}>Batal</button>
              <button className="admin-primary-button" disabled={saving}>{saving ? 'Menyimpan...' : editingId ? 'Simpan perubahan' : 'Tambah data'}</button>
            </div>
          </form>
        </div>
      </div>}
      {currentType === 'fungsi-okupasi' && formOpen && <div className="admin-modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && resetForm()}>
        <div className="admin-modal" role="dialog" aria-modal="true" aria-labelledby="occupation-form-title">
          <div className="admin-modal-heading">
            <div><p className="admin-card-label">DATA PROFESI OKUPASI</p><h2 id="occupation-form-title">{editingId ? 'Ubah Profesi Okupasi' : 'Tambah Profesi Okupasi'}</h2></div>
            <button type="button" className="admin-modal-close" onClick={resetForm} aria-label="Tutup">&times;</button>
          </div>
          <form onSubmit={submitForm}>
            {configuration.fields.map((field) => <label key={field.key}>{field.label}{
              field.type === 'multi-checkbox'
                ? <div className="admin-multi-options">{fieldOptions(field).map((option) => <label key={option} className="admin-checkbox-option"><input type="checkbox" checked={(form[field.key] || []).includes(option)} onChange={(event) => setForm((current) => ({ ...current, [field.key]: event.target.checked ? [...(current[field.key] || []), option] : (current[field.key] || []).filter((code) => code !== option) }))}/><span>{option}</span></label>)}</div>
                : <input name={field.key} value={form[field.key]} onChange={changeForm} placeholder={field.placeholder} required />
            }</label>)}
            <div className="admin-form-actions">
              <button type="button" className="admin-cancel-button" onClick={resetForm}>Batal</button>
              <button className="admin-primary-button" disabled={saving}>{saving ? 'Menyimpan...' : editingId ? 'Simpan perubahan' : 'Tambah data'}</button>
            </div>
          </form>
        </div>
      </div>}
      {currentType === 'skkni' && formOpen && <div className="admin-modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && resetForm()}>
        <div className="admin-modal" role="dialog" aria-modal="true" aria-labelledby="skkni-form-title">
          <div className="admin-modal-heading">
            <div><p className="admin-card-label">DATA SKKNI</p><h2 id="skkni-form-title">{editingId ? 'Ubah SKKNI' : 'Tambah SKKNI'}</h2></div>
            <button type="button" className="admin-modal-close" onClick={resetForm} aria-label="Tutup">&times;</button>
          </div>
          <form onSubmit={submitForm}>
            {configuration.fields.map((field) => <label key={field.key}>{field.label}{
              field.type === 'select'
                ? <select name={field.key} value={form[field.key]} onChange={changeForm} required><option value="">Pilih status UK</option>{fieldOptions(field).map((option) => <option key={option} value={option}>{option}</option>)}</select>
                : <input name={field.key} value={form[field.key]} onChange={changeForm} placeholder={field.placeholder} required={!field.optional} />
            }</label>)}
            <div className="admin-form-actions">
              <button type="button" className="admin-cancel-button" onClick={resetForm}>Batal</button>
              <button className="admin-primary-button" disabled={saving}>{saving ? 'Menyimpan...' : editingId ? 'Simpan perubahan' : 'Tambah data'}</button>
            </div>
          </form>
        </div>
      </div>}
    </div>}
    {deleteTarget && <CenterConfirmModal
      title={`Hapus data "${deleteTarget.name || deleteTarget.code || deleteTarget.nim}"?`}
      message="Data yang dihapus tidak lagi tampil di daftar. Tindakan ini tidak dapat dibatalkan."
      confirmLabel="Hapus data"
      pending={deleting}
      onCancel={() => !deleting && setDeleteTarget(null)}
      onConfirm={confirmRemoveItem}
    />}
    {error && <CenterNotice title="Terjadi kesalahan" message={error} kind="error" onClose={() => setError('')}/>}
    {feedback && <CenterNotice title={feedback.title} message={feedback.message} kind={feedback.kind} onClose={() => setFeedback(null)}/>}
  </section>
}

function InfoPage({ type }) {
  const isProcess = type === 'cara-kerja'
  const title = isProcess ? 'Cara kerja Skillmatch' : 'Profil profesi IT'
  const description = isProcess ? 'Alur sederhana untuk mengubah transkrip akademik menjadi arah karier yang lebih terukur.' : 'Kenali enam jalur profesi yang dianalisis berdasarkan mata kuliah dan nilai akademikmu.'
  const items = isProcess ? ['Unggah transkrip akademik dalam format PDF', 'Sistem membaca mata kuliah, nilai, dan kompetensi menggunakan AI', 'Hasil analisis menampilkan profil profesi dan lowongan yang paling relevan'] : ['Sistem Analis', 'Bisnis Analis', 'Data Analis', 'Frontend Developer', 'Backend Developer', 'Software Quality Assurance']
  const profileIcons = [ServerCog, BriefcaseBusiness, BarChart3, Code2, Database, ShieldCheck]
  return <section id={type} className={`info-page ${isProcess ? '' : 'profile-page'} animate-in`}><div className="info-intro"><h1 className="mt-3 text-4xl font-bold tracking-tight md:text-5xl">{title}</h1><p className="mt-5 max-w-2xl text-lg leading-8 text-slate-500">{description}</p></div><div className={isProcess ? 'info-grid' : 'profile-grid'}>{items.map((item, index) => { const ProfileIcon = profileIcons[index]; return <article className={isProcess ? 'info-card' : 'profile-item'} key={item}>{isProcess ? <span className="info-number">0{index + 1}</span> : <span className="profile-icon"><ProfileIcon size={24}/></span>}<h2>{item}</h2></article>})}</div></section>
}

function LoginModal({ role, onClose, onSelectRole, onSubmit, message }) {
  return <div className="login-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
    <div className="login-modal" role="dialog" aria-modal="true" aria-labelledby="login-title">
      <div className="flex items-start justify-between gap-4"><div><p className="text-sm font-semibold uppercase tracking-widest text-sky-700">Akses akun</p><h2 id="login-title" className="mt-2 text-2xl font-bold">Login Skillmatch</h2></div><button type="button" onClick={onClose} className="login-close" aria-label="Tutup login">&times;</button></div>
      {!role && <div className="mt-7 grid gap-3 sm:grid-cols-2"><button type="button" onClick={() => onSelectRole('user')} className="login-role"><span className="login-role-title">User</span><span>Masuk dengan NIM</span></button><button type="button" onClick={() => onSelectRole('admin')} className="login-role"><span className="login-role-title">Admin</span><span>Kelola data dan sistem</span></button></div>}
      {role && <form className="mt-7 space-y-4" onSubmit={onSubmit}><button type="button" onClick={() => onSelectRole(null)} className="mb-2 text-sm font-semibold text-sky-700">&larr; Pilih role lain</button><label className="login-label">{role === 'user' ? 'NIM' : 'Username'}<input className="login-input" name={role === 'user' ? 'nim' : 'username'} type="text" inputMode={role === 'user' ? 'numeric' : undefined} placeholder={role === 'user' ? 'Masukkan NIM' : 'Masukkan username'} required /></label><label className="login-label">Password<input className="login-input" name="password" type="password" placeholder="Masukkan password" required /></label><button type="submit" className="login-submit">Login sebagai {role === 'user' ? 'User' : 'Admin'}</button>{message && <p className={`rounded-lg p-3 text-sm ${role === 'admin' ? 'bg-sky-50 text-sky-700' : 'bg-red-50 text-red-700'}`}>{message}</p>}</form>}
    </div>
  </div>
}

function StudentPasswordModal({ nim, sessionToken, onClose, onSessionExpired }) {
  const [saving, setSaving] = useState(false)
  const [feedback, setFeedback] = useState(null)

  async function submitPasswordChange(event) {
    event.preventDefault()
    const form = event.currentTarget
    const values = new FormData(form)
    const currentPassword = String(values.get('current_password') || '')
    const newPassword = String(values.get('new_password') || '')
    const confirmPassword = String(values.get('confirm_password') || '')

    if (newPassword !== confirmPassword) {
      setFeedback({ type: 'error', text: 'Konfirmasi password baru tidak cocok.' })
      return
    }
    if (currentPassword === newPassword) {
      setFeedback({ type: 'error', text: 'Password baru harus berbeda dari password saat ini.' })
      return
    }

    setSaving(true)
    setFeedback(null)
    try {
      const response = await fetch(`${API}/api/student/change-password`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${sessionToken}`,
        },
        body: JSON.stringify({
          nim,
          current_password: currentPassword,
          new_password: newPassword,
        }),
      })
      const result = await response.json()
      if (response.status === 401) {
        onSessionExpired()
        return
      }
      if (!response.ok) throw new Error(result.detail || 'Password gagal diubah.')
      form.reset()
      setFeedback({ type: 'success', text: result.message || 'Password berhasil diubah.' })
    } catch (error) {
      setFeedback({ type: 'error', text: error.message })
    } finally {
      setSaving(false)
    }
  }

  return <div
    className="admin-modal-backdrop"
    role="presentation"
    onMouseDown={(event) => event.target === event.currentTarget && !saving && onClose()}
    onKeyDown={(event) => event.key === 'Escape' && !saving && onClose()}
  >
    <section className="admin-modal student-password-modal" role="dialog" aria-modal="true" aria-labelledby="student-password-title">
      <header className="student-password-heading">
        <div>
          <p className="text-xs font-bold tracking-widest text-sky-700">KEAMANAN AKUN</p>
          <h2 id="student-password-title">Ganti password</h2>
          <p>Gunakan password minimal 8 karakter.</p>
        </div>
        <button type="button" className="admin-modal-close" onClick={onClose} disabled={saving} aria-label="Tutup form ganti password">
          <X size={19} aria-hidden="true"/>
        </button>
      </header>
      <form className="student-password-form" onSubmit={submitPasswordChange}>
        <label>Password saat ini<input autoFocus type="password" name="current_password" autoComplete="current-password" required maxLength={128} /></label>
        <label>Password baru<input type="password" name="new_password" autoComplete="new-password" required minLength={8} maxLength={128} /></label>
        <label>Konfirmasi password baru<input type="password" name="confirm_password" autoComplete="new-password" required minLength={8} maxLength={128} /></label>
        {feedback && <p className={`student-password-feedback ${feedback.type}`} role={feedback.type === 'error' ? 'alert' : 'status'}>{feedback.text}</p>}
        <div className="student-password-actions">
          <button type="button" className="admin-cancel-button" onClick={onClose} disabled={saving}>Batal</button>
          <button type="submit" className="admin-primary-button" disabled={saving}>{saving ? 'Menyimpan...' : 'Simpan password'}</button>
        </div>
      </form>
    </section>
  </div>
}

function Results({ data, reset }) {
  const [expanded, setExpanded] = useState(false)
  const [skkniModalOpen, setSkkniModalOpen] = useState(false)
  const [jobs, setJobs] = useState(data.jobs || [])
  const [jobPage, setJobPage] = useState(1)
  const [jobMeta, setJobMeta] = useState({ total: data.total || jobs.length, has_next: Boolean(data.has_next) })
  const [jobFilters, setJobFilters] = useState({ location: '', remote: '', employment_type: '' })
  const [jobsLoading, setJobsLoading] = useState(false)
  const [jobsError, setJobsError] = useState('')
  const skkniTriggerRef = useRef(null)
  const skkniCloseRef = useRef(null)
  const top = data.top_profile
  const relevantSkkniUnits = Array.isArray(top.skkni_units) ? top.skkni_units : []

  useEffect(() => {
    if (!skkniModalOpen) return

    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    skkniCloseRef.current?.focus()

    function closeOnEscape(event) {
      if (event.key === 'Escape') setSkkniModalOpen(false)
    }

    document.addEventListener('keydown', closeOnEscape)
    return () => {
      document.body.style.overflow = previousOverflow
      document.removeEventListener('keydown', closeOnEscape)
      skkniTriggerRef.current?.focus()
    }
  }, [skkniModalOpen])

  useEffect(() => {
    const params = new URLSearchParams({
      profile: top.name,
      page: String(jobPage),
      page_size: '12',
    })
    Object.entries(jobFilters).forEach(([key, value]) => value && params.set(key, value))
    setJobsLoading(true)
    setJobsError('')
    fetch(`${API}/api/jobs?${params}`)
      .then(async (response) => {
        const result = await response.json()
        if (!response.ok) throw new Error(result.detail || 'Lowongan gagal dimuat.')
        return result
      })
      .then((result) => {
        setJobs(result.jobs)
        setJobMeta(result)
      })
      .catch((error) => setJobsError(error.message))
      .finally(() => setJobsLoading(false))
  }, [jobPage, jobFilters, top.name])

  function changeJobFilter(event) {
    setJobPage(1)
    setJobFilters((current) => ({ ...current, [event.target.name]: event.target.value }))
  }

  return <section className="animate-in">
    <div className="mb-10 flex flex-wrap items-end justify-between gap-4"><div><p className="mb-3 text-sm font-semibold text-sky-700">HASIL ANALISIS · {data.filename}</p><h1 className="text-4xl font-bold tracking-tight">Profil karier yang paling cocok</h1></div><button onClick={reset} className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm font-semibold hover:border-sky-500">Analisis file lain</button></div>
    <div className="grid gap-6 lg:grid-cols-[1.1fr_.9fr]">
      <div className="result-hero">
        <div>
          <p className="text-sm font-semibold text-sky-700">REKOMENDASI UTAMA</p>
          <h2 className="mt-3 text-3xl font-bold">{top.name}</h2>
          <p className="mt-3 max-w-lg leading-7 text-slate-500">{top.description}</p>
          <div className="mt-7 flex items-center gap-4"><ScoreRing value={top.match} color={top.color} large/><div><p className="font-bold">Match score</p><p className="text-sm text-slate-500">Berdasarkan kompetensi SKKNI</p></div></div>
        </div>
      </div>
      <div className="panel result-skkni-summary">
        <div className="result-skkni-summary-heading">
          <div>
            <p className="result-skkni-eyebrow">KOMPETENSI PROFESI</p>
            <h3>Unit Kompetensi SKKNI yang relevan</h3>
            <p className="result-skkni-summary-description">Lihat detail unit kompetensi, mata kuliah, dan CPL yang mendukung rekomendasi ini.</p>
          </div>
          <span className="result-skkni-count">{relevantSkkniUnits.length} unit</span>
        </div>
        <button
          ref={skkniTriggerRef}
          type="button"
          className="result-skkni-open"
          onClick={() => setSkkniModalOpen(true)}
          disabled={!relevantSkkniUnits.length}
          aria-haspopup="dialog"
          aria-expanded={skkniModalOpen}
        >
          <Eye size={17} aria-hidden="true"/>
          {relevantSkkniUnits.length ? 'Lihat detail SKKNI' : 'Belum ada unit SKKNI'}
          {relevantSkkniUnits.length > 0 && <ArrowRight size={16} aria-hidden="true"/>}
        </button>
      </div>
    </div>
    {skkniModalOpen && <div
      className="result-skkni-modal-backdrop"
      role="presentation"
      onMouseDown={(event) => event.target === event.currentTarget && setSkkniModalOpen(false)}
    >
      <section className="result-skkni-modal" role="dialog" aria-modal="true" aria-labelledby="result-skkni-modal-title" aria-describedby="result-skkni-modal-description">
        <header className="result-skkni-modal-heading">
          <div>
            <p className="result-skkni-eyebrow">DETAIL KOMPETENSI</p>
            <h2 id="result-skkni-modal-title">Unit Kompetensi SKKNI</h2>
            <p id="result-skkni-modal-description">Kompetensi yang relevan dengan profil {top.name}.</p>
          </div>
          <div className="result-skkni-modal-actions">
            <span className="result-skkni-count">{relevantSkkniUnits.length} unit</span>
            <button ref={skkniCloseRef} type="button" className="result-skkni-close" onClick={() => setSkkniModalOpen(false)} aria-label="Tutup detail SKKNI">
              <X size={19} aria-hidden="true"/>
            </button>
          </div>
        </header>
        <div className="result-skkni-modal-content">
          {relevantSkkniUnits.length ? <div className="result-skkni-list">
            {relevantSkkniUnits.map((unit) => <article className="result-skkni-item" key={unit.code}>
              <div className="result-skkni-item-heading"><div><span className="result-competency-code">{unit.code}</span><h5>{unit.title || 'Judul unit belum tersedia.'}</h5></div><span className="result-skkni-relevance">{Math.round(Number(unit.relevance || 0) * 100)}%</span></div>
              <p>{unit.description || 'Deskripsi unit kompetensi belum tersedia.'}</p>
              {unit.courses?.length > 0 && <small>Mata kuliah terkait: {unit.courses.join(', ')}</small>}
              {unit.cpls?.length > 0 && <div className="result-skkni-related-cpls">
                <p>CPL terkait</p>
                {unit.cpls.map((cpl) => <div className="result-skkni-related-cpl" key={cpl.code}>
                  <span className="result-competency-code">{cpl.code}</span>
                  <span>{cpl.description || 'Deskripsi CPL belum tersedia.'}</span>
                </div>)}
              </div>}
            </article>)}
          </div> : <p className="result-competency-empty">Belum ada detail unit SKKNI pada hasil pencocokan ini.</p>}
        </div>
      </section>
    </div>}
    <div className="mt-8 grid gap-6 lg:grid-cols-[.9fr_1.1fr]">
      <div className="panel">
        <div className="flex items-center justify-between"><h3 className="font-bold">Profil lainnya</h3><ChevronDown size={18} className="text-slate-400"/></div>
        <div className="mt-4 space-y-2">{data.profiles.slice(1, expanded ? 6 : 4).map(profile => <div key={profile.name} className="flex items-center gap-3 rounded-xl p-3 hover:bg-slate-50"><ScoreRing value={profile.match} color={profile.color}/><span className="flex-1 text-sm font-semibold">{profile.name}</span><ArrowRight size={16} className="text-slate-300"/></div>)}</div>
        <button onClick={() => setExpanded(!expanded)} className="mt-4 w-full text-sm font-semibold text-sky-700">{expanded ? 'Tampilkan lebih sedikit' : 'Lihat semua profil'}</button>
      </div>
      <div className="panel">
        <div className="flex items-center justify-between">
          <div><p className="text-xs font-bold tracking-widest text-sky-700">LOWONGAN TERBARU</p><h3 className="mt-1 text-xl font-bold">Peluang untukmu</h3></div>
          <BriefcaseBusiness className="text-sky-600" size={22}/>
        </div>
        <div className="job-filters">
          <select name="location" value={jobFilters.location} onChange={changeJobFilter} aria-label="Filter lokasi"><option value="">Semua lokasi</option><option value="Indonesia">Indonesia</option></select>
          <select name="remote" value={jobFilters.remote} onChange={changeJobFilter} aria-label="Filter cara kerja"><option value="">Remote dan on-site</option><option value="true">Remote</option><option value="false">On-site</option></select>
          <select name="employment_type" value={jobFilters.employment_type} onChange={changeJobFilter} aria-label="Filter tipe pekerjaan"><option value="">Semua tipe</option><option value="full-time">Full-time</option><option value="part-time">Part-time</option><option value="contract">Contract</option><option value="internship">Internship</option></select>
        </div>
        {jobsError && <p className="admin-error">{jobsError}</p>}
        <div className="mt-4">
          {jobsLoading ? <p className="py-4 text-sm text-slate-500">Memuat lowongan...</p> : jobs.length ? <div className="job-listings">
            {jobs.map((job) => <article key={`${job.title}-${job.company}-${job.url}`} className="job-listing">
              <div className="job-icon"><BriefcaseBusiness size={18}/></div>
              <div className="job-listing-details">
                <h4 className="job-listing-title">{job.title}</h4>
                <p className="job-listing-company"><span>{job.company}</span><span aria-hidden="true">·</span><span>{job.type}</span></p>
                <p className="job-listing-location"><MapPin size={13} aria-hidden="true"/><span>{job.location}{job.posted && ` · ${new Date(job.posted).toLocaleDateString('id-ID')}`}</span></p>
              </div>
              <span className="job-listing-match">{job.match}% match</span>
              {job.url ? <a className="job-listing-link" href={job.url} target="_blank" rel="noreferrer" aria-label={`Buka lowongan ${job.title}`}><ExternalLink size={17}/></a> : <span className="job-listing-link-placeholder" aria-hidden="true"/>}
            </article>)}
          </div> : <p className="py-4 text-sm text-slate-500">Lowongan Findwork belum ditemukan untuk filter ini.</p>}
        </div>
        <div className="job-pagination">
          <span>{jobMeta.total || 0} lowongan ditemukan</span>
          <div><button disabled={jobPage === 1 || jobsLoading} onClick={() => setJobPage((page) => page - 1)}>Sebelumnya</button><strong>Halaman {jobPage}</strong><button disabled={!jobMeta.has_next || jobsLoading} onClick={() => setJobPage((page) => page + 1)}>Berikutnya</button></div>
        </div>
      </div>
    </div>
  </section>
}
