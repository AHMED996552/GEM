import React, { useState } from 'react'

import { Chat } from '../features/chat'
import { Home } from '../features/home'
import { MapExplorer } from '../features/map'
import { Explore } from '../features/explore'
import { TourFollower } from '../features/tour'

import './app.css'

type View = 'home' | 'map' | 'explore' | 'concierge' | 'tours'

const TABS: Array<{ id: View; label: string }> = [
  { id: 'home', label: 'Home' },
  { id: 'map', label: 'Museum map' },
  { id: 'explore', label: 'Artefacts & eras' },
  { id: 'concierge', label: 'Concierge' },
  { id: 'tours', label: 'Tours' },
]

export const App: React.FC = () => {
  const [view, setView] = useState<View>('home')

  return (
    <div className="gem-app">
      <nav className="gem-nav" aria-label="Sections">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            className={view === tab.id ? 'gem-nav-tab gem-nav-tab-active' : 'gem-nav-tab'}
            aria-current={view === tab.id ? 'page' : undefined}
            onClick={() => setView(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </nav>
      {view === 'home' && <Home />}
      {view === 'map' && <MapExplorer />}
      {view === 'explore' && <Explore />}
      {view === 'concierge' && <Chat />}
      {view === 'tours' && <TourFollower />}
    </div>
  )
}
