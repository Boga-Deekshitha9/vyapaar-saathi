import type { Metadata } from 'next';
import '@fontsource/manrope/400.css';
import '@fontsource/manrope/500.css';
import '@fontsource/manrope/600.css';
import '@fontsource/manrope/700.css';
import '@fontsource/inter/400.css';
import '@fontsource/inter/500.css';
import '@fontsource/inter/600.css';
import './globals.css';
import { BusinessStoreProvider } from '@/hooks/useBusinessStore';
import { ToastContainer } from '@/components/ui/ToastContainer';

export const metadata: Metadata = {
  title: 'Vyapaar Saathi — Voice-First AI Business Companion',
  description:
    'Your business. Your language. Your voice. Manage sales, stock, expenses and customers naturally in Telugu, Hindi and English.',
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#F8F7F2] text-[#20332F] antialiased">
        <BusinessStoreProvider>
          {children}
          <ToastContainer />
        </BusinessStoreProvider>
      </body>
    </html>
  );
}
