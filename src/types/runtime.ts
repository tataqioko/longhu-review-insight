export interface PlatformDefinition {
  id: string
  name: string
  accentClass: string
}

export interface RuntimeStatus {
  ready: boolean
  backendReady: boolean
  browserReady: boolean
  nodeReady: boolean
  semanticModelReady: boolean
  bundled: boolean
  dataDir: string
  message: string
}

export interface RuntimeEventPayload {
  kind: 'log' | 'platformStarted' | 'platformCompleted' | 'analysisStarted' | 'analysisCompleted' | 'cancelled'
  level: 'info' | 'success' | 'warning' | 'error'
  message: string
  platform?: string | null
  progress?: number | null
}

export interface RuntimeLogEntry {
  id: number
  timestamp: string
  level: RuntimeEventPayload['level']
  message: string
}

export interface AnalysisSummary {
  totalComments: number
  positiveComments: number
  neutralComments: number
  negativeComments: number
  unknownComments: number
  wordclouds: string[]
  generatedAt: string
  excludedWords: string[]
  focusKeywords: Record<string, FocusKeyword[]>
}

export interface FocusKeyword {
  word: string
  count: number
  aspect: string
}

export interface AnalysisOptions {
  excludedWords: string[]
}

export interface ResultImage {
  name: string
  dataUrl: string
}

export interface AnalysisResults {
  available: boolean
  summary: AnalysisSummary
  images: ResultImage[]
}
