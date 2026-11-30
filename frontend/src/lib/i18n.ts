import { BusinessCategory, LanguageCode } from '@/types';

export const LANGUAGE_OPTIONS: {
  code: LanguageCode;
  name: string;
  nativeName: string;
  speechLocale: string;
}[] = [
  { code: 'te', name: 'Telugu', nativeName: 'తెలుగు', speechLocale: 'te-IN' },
  { code: 'hi', name: 'Hindi', nativeName: 'हिन्दी', speechLocale: 'hi-IN' },
  { code: 'en', name: 'English', nativeName: 'English', speechLocale: 'en-IN' },
];

export const BUSINESS_CATEGORY_LABELS: Record<
  BusinessCategory,
  { label: string; description: string; sampleUnit: string }
> = {
  saree: {
    label: 'Saree and clothing store',
    description: 'Silk, cotton, festive sarees, dress materials & apparel',
    sampleUnit: 'pcs',
  },
  boutique: {
    label: 'Boutique',
    description: 'Designer wear, custom ethnic outfits & accessories',
    sampleUnit: 'pcs',
  },
  grocery: {
    label: 'Grocery store',
    description: 'Daily staples, grains, spices & household essentials',
    sampleUnit: 'packs',
  },
  jewellery: {
    label: 'Jewellery',
    description: 'Traditional, imitation & bridal jewellery',
    sampleUnit: 'sets',
  },
  tailoring: {
    label: 'Tailoring',
    description: 'Blouse stitching, alterations & custom tailoring orders',
    sampleUnit: 'orders',
  },
  handicrafts: {
    label: 'Handicrafts',
    description: 'Artisan decor, handloom & handmade gift items',
    sampleUnit: 'pcs',
  },
  food: {
    label: 'Home-based food business',
    description: 'Pickles, snacks, sweets, tiffins & homemade treats',
    sampleUnit: 'boxes',
  },
  other: {
    label: 'Other small business',
    description: 'Retail counter, local service or neighbourhood shop',
    sampleUnit: 'units',
  },
};

export const UI_TRANSLATIONS: Record<
  LanguageCode,
  {
    greetingMorning: string;
    dashboardSubtitle: string;
    voiceWelcome: string;
    voiceSubprompt: string;
    tapToSpeak: string;
    listeningLabel: string;
    languageBadge: string;
    sampleTeluguPhrase: string;
  }
> = {
  te: {
    greetingMorning: 'Good morning',
    dashboardSubtitle: "Here's what's happening with your business today.",
    voiceWelcome: 'నమస్కారం! ఈరోజు మీ వ్యాపారంలో నేను ఎలా సహాయపడగలను?',
    voiceSubprompt: 'Hello! How can I help with your business today?',
    tapToSpeak: 'మాట్లాడటానికి నొక్కండి • Tap to Speak',
    listeningLabel: 'వింటున్నాను... (Listening in Telugu / English)',
    languageBadge: 'తెలుగు (Telugu)',
    sampleTeluguPhrase: 'ఈరోజు ₹2,500 చొప్పున మూడు చీరలు అమ్మాను.',
  },
  hi: {
    greetingMorning: 'Good morning',
    dashboardSubtitle: "Here's what's happening with your business today.",
    voiceWelcome: 'नमस्ते! आज मैं आपके व्यापार में क्या मदद कर सकता हूँ?',
    voiceSubprompt: 'Hello! How can I help with your business today?',
    tapToSpeak: 'बोलने के लिए दबाएं • Tap to Speak',
    listeningLabel: 'सुन रहा हूँ... (Listening in Hindi / English)',
    languageBadge: 'हिन्दी (Hindi)',
    sampleTeluguPhrase: 'आज मैंने ₹2,500 में तीन साड़ियाँ बेचीं।',
  },
  en: {
    greetingMorning: 'Good morning',
    dashboardSubtitle: "Here's what's happening with your business today.",
    voiceWelcome: 'Hello! How can I help with your business today?',
    voiceSubprompt: 'Speak naturally to log sales, stock, expenses, or check dues.',
    tapToSpeak: 'Tap to Speak',
    listeningLabel: 'Listening... Speak naturally',
    languageBadge: 'English (India)',
    sampleTeluguPhrase: 'I sold three sarees for ₹2,500 each today.',
  },
};
