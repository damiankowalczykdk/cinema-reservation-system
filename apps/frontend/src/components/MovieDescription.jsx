import { useState } from 'react'
import { useI18n } from '../i18n/LanguageContext.jsx'

const PREVIEW_LENGTH = 100

// index of the last word boundary that still fits in the preview
function previewEnd(text) {
  const lastSpace = text.lastIndexOf(' ', PREVIEW_LENGTH)
  return lastSpace > 0 ? lastSpace : PREVIEW_LENGTH
}

function MovieDescription({ text }) {
  const { t } = useI18n()
  const [expanded, setExpanded] = useState(false)

  if (text.length <= PREVIEW_LENGTH) return <p className="movie-hero__desc">{text}</p>

  return (
    <div className="movie-hero__desc">
      <p>{expanded ? text : `${text.slice(0, previewEnd(text))}…`}</p>
      <button
        type="button"
        className="movie-hero__toggle"
        aria-expanded={expanded}
        onClick={() => setExpanded(!expanded)}
      >
        {expanded ? t('movie.collapseDescription') : t('movie.expandDescription')}
      </button>
    </div>
  )
}

export default MovieDescription
