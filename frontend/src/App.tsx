import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { AuthProvider, useAuth } from './auth'
import Layout from './components/Layout'
import { ToastProvider } from './components/ToastProvider'
import LoginPage from './pages/LoginPage'
import DashboardPage from './pages/DashboardPage'
import CustomersPage from './pages/CustomersPage'
import CustomerDetailPage from './pages/CustomerDetailPage'
import LeadsPage from './pages/LeadsPage'
import WebsiteDataPage from './pages/WebsiteDataPage'
import BillingPage from './pages/BillingPage'
import BillingWorkspacePage from './pages/billing/BillingWorkspacePage'
import BillingDashboardPage from './pages/billing/BillingDashboardPage'
import BillingSettingsPage from './pages/billing/BillingSettingsPage'
import BillingEstimatesPage from './pages/billing/BillingEstimatesPage'
import BillingPaymentsPage from './pages/billing/BillingPaymentsPage'
import BillingRecurringPage from './pages/billing/BillingRecurringPage'
import BillingInvoicesPage from './pages/billing/BillingInvoicesPage'
import ServicesPage from './pages/ServicesPage'
import EmailPage from './pages/EmailPage'
import DocumentsPage from './pages/DocumentsPage'
import DiagramsPage from './pages/DiagramsPage'
import AiPage from './pages/AiPage'
import AssistOnePage from './pages/AssistOnePage'
import AdminPage from './pages/AdminPage'
import MeetingsPage from './pages/MeetingsPage'
import PasswordManagerPage from './pages/PasswordManagerPage'
import ConfigurationPage from './pages/ConfigurationPage'
import PublicMeetingPage from './pages/PublicMeetingPage'
import SalesPage from './pages/SalesPage'
import QuotesPage from './pages/sales/QuotesPage'
import InvoicePage from './pages/sales/InvoicePage'
import PaymentReceivedPage from './pages/sales/PaymentReceivedPage'
import PaymentLinkPage from './pages/sales/PaymentLinkPage'
import ManageServicesPage from './pages/manage-services/ManageServicesPage'
import CategoriesPage from './pages/manage-services/configuration/CategoriesPage'
import CatalogPage from './pages/manage-services/configuration/CatalogPage'
import PlansPage from './pages/manage-services/configuration/PlansPage'
import ComparisonPage from './pages/manage-services/configuration/ComparisonPage'
import SlaPage from './pages/manage-services/configuration/SlaPage'
import ChangeSlaPage from './pages/manage-services/configuration/ChangeSlaPage'
import DiscoveryPage from './pages/manage-services/requirements/DiscoveryPage'
import QuestionnairePage from './pages/manage-services/requirements/QuestionnairePage'
import InfrastructurePage from './pages/manage-services/requirements/InfrastructurePage'
import WorkloadsPage from './pages/manage-services/requirements/WorkloadsPage'
import AssignmentsPage from './pages/manage-services/requirements/AssignmentsPage'
import SummaryPage from './pages/manage-services/requirements/SummaryPage'
import IncidentsPage from './pages/manage-services/operations/IncidentsPage'
import ChangesPage from './pages/manage-services/operations/ChangesPage'

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 15_000, retry: 1 } },
})

function Protected() {
  const { user, loading } = useAuth()
  if (loading)
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <div className="h-10 w-10 animate-spin rounded-full border-2 border-brand-teal/20 border-t-brand-teal" />
          <span className="font-display text-sm font-semibold text-slate-500">Loading</span>
        </div>
      </div>
    )
  if (!user) return <Navigate to="/login" replace />
  return <Layout />
}

function AdminOnly({ children }: { children: ReactNode }) {
  const { user } = useAuth()
  if (!user?.is_admin) return <Navigate to="/" replace />
  return <>{children}</>
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ToastProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route element={<Protected />}>
                <Route path="/" element={<DashboardPage />} />
                <Route path="/customers" element={<CustomersPage />} />
                <Route path="/customers/:id" element={<CustomerDetailPage />} />
                <Route path="/leads" element={<LeadsPage />} />
                <Route path="/website-data" element={<WebsiteDataPage />} />
                <Route path="/website-leads" element={<Navigate to="/website-data" replace />} />
                <Route path="/billing" element={<BillingWorkspacePage />}>
                  <Route index element={<BillingDashboardPage />} />
                  <Route path="customers" element={<BillingPage />} />
                  <Route path="invoices" element={<BillingInvoicesPage />} />
                  <Route path="estimates" element={<BillingEstimatesPage />} />
                  <Route path="payments" element={<BillingPaymentsPage />} />
                  <Route path="recurring" element={<BillingRecurringPage />} />
                  <Route path="settings" element={<BillingSettingsPage />} />
                </Route>
                <Route path="/services" element={<ServicesPage />} />
                <Route path="/manage-services" element={<ManageServicesPage />}>
                  <Route index element={<Navigate to="configuration/categories" replace />} />
                  <Route path="configuration/categories" element={<CategoriesPage />} />
                  <Route path="configuration/catalog" element={<CatalogPage />} />
                  <Route path="configuration/plans" element={<PlansPage />} />
                  <Route path="configuration/comparison" element={<ComparisonPage />} />
                  <Route path="configuration/sla" element={<SlaPage />} />
                  <Route path="configuration/change-sla" element={<ChangeSlaPage />} />
                  <Route path="requirements/discovery" element={<DiscoveryPage />} />
                  <Route path="requirements/questionnaire" element={<QuestionnairePage />} />
                  <Route path="requirements/infrastructure" element={<InfrastructurePage />} />
                  <Route path="requirements/workloads" element={<WorkloadsPage />} />
                  <Route path="requirements/assignments" element={<AssignmentsPage />} />
                  <Route path="requirements/summary" element={<SummaryPage />} />
                  <Route path="requirements" element={<Navigate to="requirements/discovery" replace />} />
                  <Route path="operations/incidents" element={<IncidentsPage />} />
                  <Route path="operations/changes" element={<ChangesPage />} />
                  <Route path="operations" element={<Navigate to="operations/incidents" replace />} />
                </Route>
                <Route path="/email" element={<EmailPage />} />
                <Route path="/documents" element={<DocumentsPage />} />
                <Route path="/diagrams" element={<DiagramsPage />} />
                <Route path="/ai" element={<Navigate to="/ai/assistone" replace />} />
                <Route path="/ai/assistone" element={<AssistOnePage />} />
                <Route path="/ai/generate" element={<AiPage />} />
                <Route path="/meetings" element={<MeetingsPage />} />
                <Route path="/sales" element={<SalesPage />}>
                  <Route index element={<Navigate to="quotes" replace />} />
                  <Route path="quotes" element={<QuotesPage />} />
                  <Route path="invoice" element={<InvoicePage />} />
                  <Route path="payment-received" element={<PaymentReceivedPage />} />
                  <Route path="payment-link" element={<PaymentLinkPage />} />
                </Route>
                <Route path="/passwords" element={<PasswordManagerPage />} />
                <Route path="/configuration" element={<AdminOnly><ConfigurationPage /></AdminOnly>} />
                <Route path="/admin" element={<AdminOnly><AdminPage /></AdminOnly>} />
              </Route>
              <Route path="/public/meetings/:token" element={<PublicMeetingPage />} />
              <Route path="/public/meetings/:token/:action" element={<PublicMeetingPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
        </ToastProvider>
      </AuthProvider>
    </QueryClientProvider>
  )
}