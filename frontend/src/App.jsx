
import { Routes, Route } from 'react-router-dom'

import Navbar from './components/Navbar'

import Landing from './pages/Landing'
import Dashboard from './pages/Dashboard'
import Discovery from './pages/Discovery'
import PaperDetails from './pages/PaperDetails'
import ResearchInfo from './pages/ResearchInfo'
import DataHub from './pages/Datahub'
import Collaboration from './pages/Collaboration'
import Analytics from './pages/Analytics'
import Settings from './pages/Settings'
import Login from './pages/Login'

import Analysis from './pages/Analysis'
import Library from './pages/Library'

function App() {
  return (
    <Routes>
      <Route
        path="/"
        element={
          <>
            <Navbar />
            <Landing />
          </>
        }
      />

      <Route path="/dashboard" element={<Dashboard />} />
      <Route path="/discovery" element={<Discovery />} />
      <Route path="/paper-details" element={<PaperDetails />} />
      <Route path="/research-info" element={<ResearchInfo />} />
      <Route path="/datahub" element={<DataHub />} />
      <Route path="/collaboration" element={<Collaboration />} />
      <Route path="/analytics" element={<Analytics />} />
      <Route path="/settings" element={<Settings />} />
      <Route path="/login" element={<Login />} />

      <Route path="/analysis" element={<Analysis />} />
      <Route path="/library" element={<Library />} />
    </Routes>
  )
}

export default App
