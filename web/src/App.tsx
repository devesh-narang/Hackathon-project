import { toast } from 'sonner'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Toaster } from '@/components/ui/sonner'
import { TooltipProvider } from '@/components/ui/tooltip'
import { API_BASE_URL } from '@/lib/api'

function App() {
  return (
    <TooltipProvider>
      <main className="mx-auto flex min-h-screen max-w-4xl flex-col justify-center gap-6 px-4 py-12">
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="text-2xl">DPDP-Shield</CardTitle>
              <Badge variant="secondary">Frontend Ready</Badge>
            </div>
            <CardDescription>
              Keep Aadhaar, PAN and UPI out of your logs and AI prompts.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap items-center justify-between gap-4">
            <p className="text-sm text-muted-foreground">
              API base URL:{' '}
              <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-xs text-foreground">
                {API_BASE_URL || '/api (dev proxy)'}
              </code>
            </p>
            <Button
              type="button"
              onClick={() => toast.info('DPDP-Shield playground setup complete.')}
            >
              Test Toast
            </Button>
          </CardContent>
        </Card>
      </main>
      <Toaster />
    </TooltipProvider>
  )
}

export default App
