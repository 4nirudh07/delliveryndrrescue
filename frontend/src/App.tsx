import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import { BrandsView } from './components/BrandsView'
import { ConversationWorkspace } from './components/ConversationWorkspace'
import { CustomerChatView } from './components/CustomerChatView'
import { DashboardView } from './components/DashboardView'
import { EvalView } from './components/EvalView'
import { Layout, type NavTab } from './components/Layout'
import { ShipmentsTable } from './components/ShipmentsTable'
import type {
  BrandConfigItem,
  ConversationDetail,
  ConversationSummary,
  EvalResults,
  OverviewMetrics,
  ShipmentRow,
  VoiceCallItem,
} from './types'

export default function App() {
  const [tab, setTab] = useState<NavTab>('overview')
  const [apiOnline, setApiOnline] = useState(true)
  const [metrics, setMetrics] = useState<OverviewMetrics | null>(null)
  const [shipments, setShipments] = useState<ShipmentRow[]>([])
  const [shipmentsTotal, setShipmentsTotal] = useState(0)
  const [loadingShipments, setLoadingShipments] = useState(false)
  const [conversations, setConversations] = useState<ConversationSummary[]>([])
  const [selectedConv, setSelectedConv] = useState<ConversationDetail | null>(null)
  const [chatConv, setChatConv] = useState<ConversationDetail | null>(null)
  const [evalResults, setEvalResults] = useState<EvalResults | null>(null)
  const [brands, setBrands] = useState<BrandConfigItem[]>([])
  const [voiceCalls, setVoiceCalls] = useState<VoiceCallItem[]>([])

  // Filters
  const [statusFilter, setStatusFilter] = useState('ALL')
  const [languageFilter, setLanguageFilter] = useState('ALL')
  const [reasonFilter, setReasonFilter] = useState('ALL')
  const [search, setSearch] = useState('')

  // Action states
  const [syncing, setSyncing] = useState(false)
  const [sendingChat, setSendingChat] = useState(false)
  const [creatingNdr, setCreatingNdr] = useState(false)
  const [actionNote, setActionNote] = useState<string | null>(null)

  const refreshAll = useCallback(async () => {
    try {
      await api.health()
      setApiOnline(true)
      const [ov, convs] = await Promise.all([api.getOverview(), api.getConversations()])
      setMetrics(ov)
      setConversations(convs.items)
    } catch {
      setApiOnline(false)
    }
  }, [])

  const refreshShipments = useCallback(async () => {
    setLoadingShipments(true)
    try {
      const res = await api.getShipments({
        status: statusFilter,
        language: languageFilter,
        reason: reasonFilter,
        search,
      })
      setShipments(res.items)
      setShipmentsTotal(res.total)
    } finally {
      setLoadingShipments(false)
    }
  }, [statusFilter, languageFilter, reasonFilter, search])

  useEffect(() => {
    refreshAll()
    api.getEvalResults().then(setEvalResults).catch(() => {})
    api.getBrands().then((r) => setBrands(r.items)).catch(() => {})
    api.getVoiceCalls().then((r) => setVoiceCalls(r.items)).catch(() => {})
    const id = setInterval(refreshAll, 15000)
    return () => clearInterval(id)
  }, [refreshAll])

  useEffect(() => {
    refreshShipments()
  }, [refreshShipments])

  const handleSync = async () => {
    setSyncing(true)
    setActionNote(null)
    try {
      const res = await api.syncNdrs(1)
      setActionNote(`Synced ${res.fetched} NDR events (${res.new_events} new, ${res.deduplicated} deduplicated).`)
      await Promise.all([refreshAll(), refreshShipments()])
    } catch (err) {
      setActionNote(`TMS Sync error: ${err instanceof Error ? err.message : String(err)}`)
    } finally {
      setSyncing(false)
    }
  }

  const handleReconcile = async () => {
    try {
      const res = await api.reconcileWrites()
      setActionNote(`Reconciliation complete: ${res.checked} checked, ${res.confirmed} confirmed, ${res.still_uncertain} uncertain, ${res.failed} failed.`)
      await refreshAll()
    } catch (err) {
      setActionNote(`Reconciliation failed: ${err instanceof Error ? err.message : String(err)}`)
    }
  }

  const handleProcessReminders = async () => {
    try {
      const res = await api.processReminders()
      setActionNote(`Reminder sweep: ${res.sent} sent, ${res.skipped} skipped, ${res.escalated} escalated to ops.`)
      await refreshAll()
    } catch (err) {
      setActionNote(`Reminder sweep failed: ${err instanceof Error ? err.message : String(err)}`)
    }
  }

  const handleSelectWorkspaceConv = async (id: string) => {
    const detail = await api.getConversation(id)
    setSelectedConv(detail)
  }

  const handleOpenShipment = async (row: ShipmentRow) => {
    if (row.conversation_id) {
      await handleSelectWorkspaceConv(row.conversation_id)
      setTab('workspace')
    }
  }

  const handleStartChat = async (awb: string, switchToChat = true) => {
    try {
      const detail = await api.startConversation(awb, 'chat')
      setChatConv(detail)
      setSelectedConv(detail)
      if (switchToChat) setTab('chat')
      await Promise.all([refreshAll(), refreshShipments()])
    } catch (err) {
      setActionNote(`Failed to start conversation: ${err instanceof Error ? err.message : String(err)}`)
    }
  }

  const handleCreateSandboxNdr = async (reason: string, language: string, name: string) => {
    setCreatingNdr(true)
    try {
      const created = await api.createSandboxNdr({ reason_code: reason, language, customer_name: name })
      const detail = await api.startConversation(created.awb, 'chat')
      setChatConv(detail)
      setSelectedConv(detail)
      await Promise.all([refreshAll(), refreshShipments()])
    } catch (err) {
      setActionNote(`Sandbox NDR error: ${err instanceof Error ? err.message : String(err)}`)
    } finally {
      setCreatingNdr(false)
    }
  }

  const handleSendChatMessage = async (text: string) => {
    if (!chatConv) return
    setSendingChat(true)
    try {
      const updated = await api.sendCustomerMessage(chatConv.id, text)
      setChatConv(updated)
      if (selectedConv?.id === updated.id) setSelectedConv(updated)
      await Promise.all([refreshAll(), refreshShipments()])
    } catch (err) {
      setActionNote(`Send failed: ${err instanceof Error ? err.message : String(err)}`)
    } finally {
      setSendingChat(false)
    }
  }

  const handleTakeover = async (id: string) => {
    const updated = await api.takeover(id)
    setSelectedConv(updated)
    if (chatConv?.id === id) setChatConv(updated)
    await refreshAll()
  }

  const handleResume = async (id: string) => {
    const updated = await api.resumeAutomation(id)
    setSelectedConv(updated)
    if (chatConv?.id === id) setChatConv(updated)
    await refreshAll()
  }

  const handleHumanMessage = async (id: string, text: string) => {
    const updated = await api.sendHumanMessage(id, text)
    setSelectedConv(updated)
    if (chatConv?.id === id) setChatConv(updated)
    await refreshAll()
  }

  const handleResolve = async (id: string, outcome: string) => {
    const updated = await api.resolveConversation(id, outcome)
    setSelectedConv(updated)
    if (chatConv?.id === id) setChatConv(updated)
    await Promise.all([refreshAll(), refreshShipments()])
  }

  const handleUpdateBrand = async (
    brand: string,
    payload: Partial<Omit<BrandConfigItem, 'brand' | 'updated_at'>>,
  ) => {
    const updated = await api.updateBrand(brand, payload)
    setBrands((prev) => prev.map((b) => (b.brand === brand ? updated : b)))
  }

  const handleTriggerVoice = async (id: string) => {
    try {
      const vc = await api.triggerVoiceCall(id)
      setVoiceCalls((prev) => [vc, ...prev])
      const updated = await api.getConversation(id)
      setSelectedConv(updated)
      setActionNote(`Voice fallback ${vc.status.toLowerCase()} for ${vc.awb} (${vc.provider}).`)
    } catch (err) {
      setActionNote(`Voice fallback failed: ${err instanceof Error ? err.message : String(err)}`)
    }
  }

  return (
    <Layout
      activeTab={tab}
      onTabChange={setTab}
      onSync={handleSync}
      syncing={syncing}
      pendingEscalations={metrics?.pending_human_intervention || 0}
      apiOnline={apiOnline}
    >
      {tab === 'overview' && (
        <DashboardView
          metrics={metrics}
          conversations={conversations}
          onReconcile={handleReconcile}
          onProcessReminders={handleProcessReminders}
          onOpenShipments={() => setTab('shipments')}
          onOpenChat={() => setTab('chat')}
          onOpenConversation={async (id) => {
            await handleSelectWorkspaceConv(id)
            setTab('workspace')
          }}
          actionNote={actionNote}
        />
      )}
      {tab === 'shipments' && (
        <ShipmentsTable
          shipments={shipments}
          total={shipmentsTotal}
          statusFilter={statusFilter}
          languageFilter={languageFilter}
          reasonFilter={reasonFilter}
          search={search}
          onStatusFilter={setStatusFilter}
          onLanguageFilter={setLanguageFilter}
          onReasonFilter={setReasonFilter}
          onSearch={setSearch}
          onOpenShipment={handleOpenShipment}
          onStartChat={(awb) => handleStartChat(awb, true)}
          loading={loadingShipments}
        />
      )}
      {tab === 'workspace' && (
        <ConversationWorkspace
          conversations={conversations}
          selected={selectedConv}
          onSelect={handleSelectWorkspaceConv}
          onTakeover={handleTakeover}
          onResume={handleResume}
          onHumanMessage={handleHumanMessage}
          onResolve={handleResolve}
          onTriggerVoice={handleTriggerVoice}
        />
      )}
      {tab === 'brands' && (
        <BrandsView
          brands={brands}
          voiceCalls={voiceCalls}
          onUpdateBrand={handleUpdateBrand}
        />
      )}
      {tab === 'chat' && (
        <CustomerChatView
          shipments={shipments}
          activeConv={chatConv}
          sending={sendingChat}
          creatingNdr={creatingNdr}
          onStartForAwb={(awb) => handleStartChat(awb, false)}
          onCreateSandboxNdr={handleCreateSandboxNdr}
          onSendMessage={handleSendChatMessage}
        />
      )}
      {tab === 'eval' && <EvalView results={evalResults} />}
    </Layout>
  )
}
