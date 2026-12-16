import { useEffect } from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { Toaster } from 'react-hot-toast';
import { bootstrapSession } from './utils/session';

import Login from './pages/Login';
import Signup from './pages/Signup';
import Layout from './components/Layout';
import ProtectedRoute from './components/ProtectedRoute';
import LandingPage from './pages/LandingPage';
import AuthCallback from './pages/AuthCallback';
import Dashboard from './pages/Dashboard';
import Expenses from './pages/expenses';
import AnalyticsPage from './pages/analytics';
import Budget from './pages/budget';
import Goals from './pages/Goals';
import Banks from './pages/Banks';
import Tax from './pages/Tax';
import Welcome from './pages/Welcome';
import Close from './pages/Close';
import MonthRequest from './pages/MonthRequest';
import SharedBooks from './pages/SharedBooks';
import SharedInvoice from './pages/SharedInvoice';
import Invoices from './pages/Invoices';
import Join from './pages/Join';
import Review from './pages/Review';
import Ask from './pages/Ask';
import Settings from './pages/settings';
import Help from './pages/Help';
import Admin from './pages/Admin';
import Invite from './pages/Invite';
import About from './pages/About';

import PublicAbout from './pages/marketing/PublicAbout';
import Pricing from './pages/marketing/Pricing';
import AiReceiptScanning from './pages/marketing/AiReceiptScanning';
import ForSmallBusiness from './pages/marketing/ForSmallBusiness';
import ForFreelancersRedirect from './pages/marketing/ForFreelancersRedirect';
import Privacy from './pages/marketing/Privacy';
import Terms from './pages/marketing/Terms';
import Refunds from './pages/marketing/Refunds';
import Area44 from './pages/marketing/Area44';
import BlogIndex from './pages/marketing/BlogIndex';
import VsExpensify from './pages/marketing/VsExpensify';
import VsShoeboxed from './pages/marketing/VsShoeboxed';
import VsQuickBooks from './pages/marketing/VsQuickBooks';
import VsFreshBooks from './pages/marketing/VsFreshBooks';
import CompareIndex from './pages/marketing/CompareIndex';
import BestReceiptScanner from './pages/marketing/blog/BestReceiptScanner';
import OrganizeReceiptsTaxes from './pages/marketing/blog/OrganizeReceiptsTaxes';
import LostReceipt from './pages/marketing/blog/LostReceipt';
import DuplicateClaims from './pages/marketing/blog/DuplicateClaims';
import ExpenseAppPricing from './pages/marketing/blog/ExpenseAppPricing';
import BestExpenseTracker from './pages/marketing/blog/BestExpenseTracker';
import ScanReceiptsPhone from './pages/marketing/blog/ScanReceiptsPhone';
import ScheduleCDeductions from './pages/marketing/blog/ScheduleCDeductions';
import EmailReceiptForwarding from './pages/marketing/blog/EmailReceiptForwarding';
import ExpensifyAlternatives from './pages/marketing/blog/ExpensifyAlternatives';
import SelfEmployedTaxDeductions from './pages/marketing/blog/SelfEmployedTaxDeductions';
import SmallBusinessExpenseTracker from './pages/marketing/blog/SmallBusinessExpenseTracker';
import CashFlowCopilot from './pages/marketing/blog/CashFlowCopilot';
import ExpenseAppAlternatives from './pages/marketing/blog/ExpenseAppAlternatives';
import BlogArticlePage from './pages/marketing/blog/BlogArticlePage';

import { PreferencesProvider } from './contexts/PreferencesContext';
import { ThemeProvider } from './contexts/ThemeContext';

export default function App() {
  useEffect(() => {
    bootstrapSession();
  }, []);

  return (
    <>
      <ThemeProvider>
      <PreferencesProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/about" element={<PublicAbout />} />
            <Route path="/pricing" element={<Pricing />} />
            <Route path="/features/ai-receipt-scanning" element={<AiReceiptScanning />} />
            <Route path="/for/small-business" element={<ForSmallBusiness />} />
            <Route path="/for/freelancers" element={<ForFreelancersRedirect />} />
            <Route path="/privacy" element={<Privacy />} />
            <Route path="/terms" element={<Terms />} />
            <Route path="/refunds" element={<Refunds />} />
            <Route path="/area44" element={<Area44 />} />
            <Route path="/blog" element={<BlogIndex />} />
            <Route path="/blog/cash-flow-copilot-guide" element={<CashFlowCopilot />} />
            <Route path="/blog/ai-expense-app-alternatives-2026" element={<ExpenseAppAlternatives />} />
            <Route path="/blog/small-business-expense-tracker" element={<SmallBusinessExpenseTracker />} />
            <Route path="/blog/expense-app-pricing-comparison-2026" element={<ExpenseAppPricing />} />
            <Route path="/blog/best-expense-tracker-for-freelancers" element={<BestExpenseTracker />} />
            <Route path="/blog/how-to-scan-receipts-with-your-phone" element={<ScanReceiptsPhone />} />
            <Route path="/blog/schedule-c-deductions-freelancers" element={<ScheduleCDeductions />} />
            <Route path="/blog/email-receipt-forwarding-guide" element={<EmailReceiptForwarding />} />
            <Route path="/blog/expensify-alternatives-for-freelancers" element={<ExpensifyAlternatives />} />
            <Route path="/blog/self-employed-tax-deductions-checklist" element={<SelfEmployedTaxDeductions />} />
            <Route path="/blog/best-receipt-scanner-for-freelancers" element={<BestReceiptScanner />} />
            <Route path="/blog/how-to-organize-receipts-for-taxes" element={<OrganizeReceiptsTaxes />} />
            <Route path="/blog/lost-receipt-business-expense" element={<LostReceipt />} />
            <Route path="/blog/duplicate-expense-claims" element={<DuplicateClaims />} />
            <Route path="/blog/:slug" element={<BlogArticlePage />} />
            <Route path="/compare" element={<CompareIndex />} />
            <Route path="/compare/zeno-vs-expensify" element={<VsExpensify />} />
            <Route path="/compare/zeno-vs-shoeboxed" element={<VsShoeboxed />} />
            <Route path="/compare/zeno-vs-quickbooks" element={<VsQuickBooks />} />
            <Route path="/compare/zeno-vs-freshbooks" element={<VsFreshBooks />} />

            <Route path="/login" element={<Login />} />
            <Route path="/signup" element={<Signup />} />
            <Route path="/auth/callback" element={<AuthCallback />} />
            {/* A month's questions, from the link in a message. No sign-in. */}
            <Route path="/request" element={<MonthRequest />} />
            {/* A year of books shared with an accountant. No sign-in. */}
            <Route path="/accountant" element={<SharedBooks />} />
            <Route path="/invoice" element={<SharedInvoice />} />
            <Route path="/join" element={<Join />} />

            <Route element={<ProtectedRoute><Layout /></ProtectedRoute>}>
              <Route path="/dashboard" element={<Dashboard />} />
              <Route path="/expenses" element={<Expenses />} />
              <Route path="/analytics" element={<AnalyticsPage />} />
              <Route path="/budget" element={<Budget />} />
              <Route path="/goals" element={<Goals />} />
              <Route path="/banks" element={<Banks />} />
              <Route path="/tax" element={<Tax />} />
              <Route path="/invoices" element={<Invoices />} />
              <Route path="/welcome" element={<Welcome />} />
              <Route path="/books" element={<Close />} />
              <Route path="/review" element={<Review />} />
              <Route path="/ask" element={<Ask />} />
              <Route path="/settings" element={<Settings />} />
              <Route path="/help" element={<Help />} />
              <Route path="/admin" element={<Admin />} />
              <Route path="/invite" element={<Invite />} />
              <Route path="/app/about" element={<About />} />
            </Route>

            <Route path="*" element={<LandingPage />} />
          </Routes>
        </BrowserRouter>

        <Toaster position="top-right" />
      </PreferencesProvider>
      </ThemeProvider>
    </>
  );
}
