import React, { useState } from 'react'

import { Chat } from '../features/chat'
import { TourFollower } from '../features/tour'

import './app.css'

type View = 'concierge' | 'tours'

const TABS: Array<{ id: View; label: string }> = [
  { id: 'concierge', label: 'Concierge' },
  { id: 'tours', label: 'Tours' },
]

export const App: React.FC = () => {
  const [view, setView] = useState<View>('concierge')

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
      {view === 'concierge' ? <Chat /> : <TourFollower />}
    </div>
  )
}
