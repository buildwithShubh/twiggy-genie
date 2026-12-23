import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import Layout from './components/Layout'
import { Loading } from './components/ui'
import { ToastProvider } from './components/Toast'
import { AuthProvider, useAuth } from './context/AuthContext'
import { CityProvider } from './context/CityContext'
import '@fontsource/inter/400.css'
import '@fontsource/inter/500.css'
import '@fontsource/inter/600.css'
import '@fontsource/playfair-display/500.css'
import '@fontsource/playfair-display/600.css'
import '@fontsource/playfair-display/500-italic.css'
import './index.css'
import Auth from './pages/Auth'
import Cart from './pages/Cart'
import { About, Contact, Help } from './pages/Info'
import Chat from './pages/Chat'
import Landing from './pages/Landing'
import Menu from './pages/Menu'
import Orders from './pages/Orders'
import Preview from './pages/Preview'
import Profile from './pages/Profile'
import Restaurants from './pages/Restaurants'
import Tracking from './pages/Tracking'

function Private({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <Loading />
  return user ? children : <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
}

const pages = { chat: <Chat />, restaurants: <Restaurants />, 'restaurants/:id': <Menu />, cart: <Cart />, preview: <Preview />, orders: <Orders />, 'orders/:id': <Tracking />, profile: <Profile /> }

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider><CityProvider><ToastProvider>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<Landing />} />
            <Route path="login" element={<Auth mode="login" />} />
            <Route path="signup" element={<Auth mode="register" />} />
            <Route path="about" element={<About />} />
            <Route path="help" element={<Help />} />
            <Route path="contact" element={<Contact />} />
            {Object.entries(pages).map(([path, page]) => <Route key={path} path={path} element={<Private>{page}</Private>} />)}
            <Route path="*" element={<div className="card">Page not found. <Link className="underline" to="/">Go home</Link></div>} />
          </Route>
        </Routes>
      </ToastProvider></CityProvider></AuthProvider>
    </BrowserRouter>
  </StrictMode>,
)
