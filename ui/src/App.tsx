import { HashRouter, Route, Routes } from 'react-router-dom'
import { ClaimsProvider } from './components/claims-context'
import Layout from './components/Layout'
import Admin from './pages/Admin'
import Dashboard from './pages/Dashboard'
import Documents from './pages/Documents'
import Milestones from './pages/Milestones'
import Risks from './pages/Risks'
import UploadPage from './pages/UploadPage'

export default function App() {
  return (
    <ClaimsProvider>
      <HashRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<Dashboard />} />
            <Route path="upload" element={<UploadPage />} />
            <Route path="documents" element={<Documents />} />
            <Route path="documents/:id" element={<Documents />} />
            <Route path="milestones" element={<Milestones />} />
            <Route path="risks" element={<Risks />} />
            <Route path="admin" element={<Admin />} />
          </Route>
        </Routes>
      </HashRouter>
    </ClaimsProvider>
  )
}
