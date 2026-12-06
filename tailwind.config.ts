import type { Config } from 'tailwindcss';

const config: Config = {
  content: [
    './index.html',
    './src/**/*.{js,ts,jsx,tsx}',
  ],
  theme: {
    screens: {
      sm: '640px',
      md: '768px',
      lg: '1024px',
      xl: '1280px',
      '2xl': '1536px',
    },
    extend: {
      colors: {
        // Brand Color Palette
        forest: '#1B5238',
        action: '#26734D',
        sage: '#4E9F76',
        'soft-mint': '#DDF4E5',
        'pale-mint': '#EDF8F0',

        // Neutrals & Surfaces
        canvas: '#F4F5F7',
        card: '#FFFFFF',
        'muted-surface': '#F8FAF8',
        'text-primary': '#17211B',
        'text-secondary': '#69756D',
        'base-border': '#E5E7EB',

        // Brand Aliases & Interactive Accents
        primary: {
          DEFAULT: '#1B5238',
          action: '#26734D',
          hover: '#133D29',
          light: '#DDF4E5',
        },
        secondary: {
          DEFAULT: '#4E9F76',
          container: '#B3EDC9',
          dark: '#33694D',
        },

        // Six Severity Pairs (Foreground + Background)
        // Calibrated for WCAG 2.2 AA Contrast Compliance (normal text >= 4.5:1)
        severity: {
          critical: {
            fg: '#991B1B', // 6.80:1 on #FEE2E2 (Passes WCAG AA)
            bg: '#FEE2E2',
            border: '#FECACA',
          },
          high: {
            fg: '#CF1919', // WCAG AA minimally darker proposal (4.52:1). Stitch original: #DC2626 (3.95:1)
            'fg-stitch': '#DC2626',
            bg: '#FEE2E2',
            border: '#FECACA',
          },
          medium: {
            fg: '#B45309', // WCAG AA minimally darker proposal (4.50:1). Stitch original: #D97706 (2.86:1)
            'fg-stitch': '#D97706',
            bg: '#FEF3C7',
            border: '#FDE68A',
          },
          low: {
            fg: '#205EE6', // WCAG AA minimally darker proposal (4.52:1). Stitch original: #2563EB (4.24:1)
            'fg-stitch': '#2563EB',
            bg: '#DBEAFE',
            border: '#BFDBFE',
          },
          info: {
            fg: '#617188', // WCAG AA minimally darker proposal (4.54:1). Stitch original: #64748B (4.34:1)
            'fg-stitch': '#64748B',
            bg: '#F1F5F9',
            border: '#E2E8F0',
          },
          passed: {
            fg: '#26734D', // 4.98:1 on #DDF4E5 (Passes WCAG AA)
            bg: '#DDF4E5',
            border: '#B3EDC9',
          },
        },
      },
      fontFamily: {
        sans: ['Inter', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'sans-serif'],
        mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'Monaco', 'Consolas', 'Liberation Mono', 'monospace'],
      },
      fontSize: {
        display: ['3rem', { lineHeight: '3.5rem', letterSpacing: '-0.03em', fontWeight: '700' }],
        'headline-lg': ['2rem', { lineHeight: '2.5rem', letterSpacing: '-0.025em', fontWeight: '600' }],
        'headline-lg-mobile': ['1.5rem', { lineHeight: '2rem', letterSpacing: '-0.02em', fontWeight: '600' }],
        'headline-md': ['1.5rem', { lineHeight: '2rem', letterSpacing: '-0.02em', fontWeight: '600' }],
        'headline-sm': ['1.25rem', { lineHeight: '1.75rem', letterSpacing: '-0.015em', fontWeight: '600' }],
        'title-lg': ['1.125rem', { lineHeight: '1.625rem', letterSpacing: '-0.01em', fontWeight: '600' }],
        'title-md': ['1rem', { lineHeight: '1.5rem', letterSpacing: '-0.005em', fontWeight: '600' }],
        'body-lg': ['1.125rem', { lineHeight: '1.75rem', letterSpacing: '0em', fontWeight: '400' }],
        'body-md': ['0.9375rem', { lineHeight: '1.5rem', letterSpacing: '0em', fontWeight: '400' }],
        'body-sm': ['0.8125rem', { lineHeight: '1.25rem', letterSpacing: '0.005em', fontWeight: '400' }],
        'label-lg': ['0.875rem', { lineHeight: '1.25rem', letterSpacing: '0.01em', fontWeight: '500' }],
        'label-md': ['0.75rem', { lineHeight: '1rem', letterSpacing: '0.03em', fontWeight: '600' }],
        'label-sm': ['0.6875rem', { lineHeight: '0.875rem', letterSpacing: '0.05em', fontWeight: '600' }],
      },
      borderRadius: {
        none: '0',
        sm: '0.25rem', // 4px
        DEFAULT: '0.5rem', // 8px
        md: '0.75rem', // 12px
        card: '1rem', // 16px card radius per Stitch spec
        lg: '1rem', // 16px
        xl: '1.5rem', // 24px
        full: '9999px',
      },
      borderWidth: {
        DEFAULT: '1px',
        1: '1px',
      },
      boxShadow: {
        'level-0': 'none',
        'level-1': '0 1px 3px rgba(23, 33, 27, 0.04), 0 1px 2px rgba(23, 33, 27, 0.02)',
        'level-2': '0 4px 6px -1px rgba(23, 33, 27, 0.06), 0 2px 4px -2px rgba(23, 33, 27, 0.04)',
        'level-3': '0 20px 25px -5px rgba(23, 33, 27, 0.08), 0 8px 10px -6px rgba(23, 33, 27, 0.04)',
        'level-4': '0 25px 50px -12px rgba(23, 33, 27, 0.15)',
      },
      spacing: {
        'space-xs': '0.25rem', // 4px
        'space-sm': '0.5rem', // 8px
        'space-md': '1rem', // 16px
        'space-lg': '1.5rem', // 24px
        'space-xl': '2rem', // 32px
        'gutter-sm': '1rem',
        gutter: '1.5rem',
        'gutter-lg': '2rem',
        'margin-mobile': '1rem',
        margin: '2rem',
        'margin-desktop': '2.5rem',
      },
    },
  },
  plugins: [],
};

export default config;
