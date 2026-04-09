/**
 * Frontend README with setup instructions
 */

# Job Apply Portal - Frontend

Modern SaaS dashboard for AI-powered job search automation. Built with Next.js 14, React 18, TypeScript, and Tailwind CSS.

## Tech Stack

- **Framework**: Next.js 14 (App Router)
- **Language**: TypeScript 5.3+
- **Styling**: Tailwind CSS 3.3 with dark mode
- **UI Components**: shadcn/ui + custom components
- **State Management**: Zustand 4.4
- **Server State**: TanStack React Query 5
- **HTTP Client**: Axios 1.6 with JWT interceptors
- **Animations**: Framer Motion 10
- **Charts**: Recharts 2.10
- **Icons**: Lucide React
- **Date Handling**: date-fns
- **Drag & Drop**: dnd-kit
- **Theme**: next-themes

## Project Structure

```
frontend/
├── app/                          # Next.js App Router
│   ├── login/                    # Auth routes (no route groups)
│   │   └── page.tsx
│   ├── register/                 # Register page
│   │   └── page.tsx
│   ├── dashboard/                # Dashboard routes (normalized)
│   │   ├── layout.tsx            # Dashboard layout with sidebar
│   │   ├── page.tsx              # Overview dashboard
│   │   ├── jobs/page.tsx         # Browse jobs
│   │   ├── applications/page.tsx # Kanban board
│   │   ├── referrals/page.tsx    # Contact management
│   │   ├── analytics/page.tsx    # Metrics & charts
│   │   ├── agents/page.tsx       # AI agent control
│   │   ├── resumes/page.tsx      # Resume upload
│   │   ├── settings/page.tsx     # User settings
│   │   └── add-job/page.tsx      # Manual job entry
│   ├── page.tsx                  # Landing page
│   ├── layout.tsx                # Root layout with providers
│   └── globals.css               # Global styles & CSS variables
│
├── components/
│   ├── ui/                       # Base UI components
│   │   ├── button.tsx
│   │   ├── input.tsx
│   │   ├── card.tsx
│   │   ├── dialog.tsx
│   │   ├── dropdown-menu.tsx
│   │   ├── tabs.tsx
│   │   ├── select.tsx
│   │   └── badge.tsx
│   ├── dashboard/                # Dashboard-specific components
│   │   ├── sidebar.tsx           # Navigation sidebar
│   │   └── navbar.tsx            # Top navbar with user menu
│   ├── jobs/                     # Job-related components
│   │   └── job-card.tsx
│   ├── applications/             # Application components
│   │   └── kanban-column.tsx
│   └── providers.tsx             # React Query & Theme providers
│
├── hooks/                        # Custom React hooks
│   ├── useAuth.ts                # Authentication logic
│   ├── useJobs.ts                # Job queries & mutations
│   ├── useApplications.ts        # Application management
│   ├── useResumes.ts             # Resume management
│   └── useReferrals.ts           # Referral management
│
├── store/                        # Zustand stores
│   ├── useAuthStore.ts           # User & auth state
│   ├── useJobStore.ts            # Jobs state
│   └── useAgentStore.ts          # Applications & referrals state
│
├── lib/
│   ├── api.ts                    # Axios instance + API functions
│   ├── utils.ts                  # Utility functions (cn, formatDate, etc.)
│   └── helpers.ts                # Additional helpers
│
├── types/
│   └── index.ts                  # TypeScript type definitions
│
├── public/                       # Static assets
│
├── middleware.ts                 # Auth middleware
├── package.json
├── tsconfig.json
├── next.config.js
├── tailwind.config.ts
├── postcss.config.js
└── .gitignore
```

## Setup Instructions

### 1. Install Dependencies

```bash
npm install
# or
yarn install
```

### 2. Environment Variables

Create a `.env.local` file:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
NEXT_PUBLIC_APP_URL=http://localhost:3000
```

### 3. Run Development Server

```bash
npm run dev
# or
yarn dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

## Key Features

### Authentication
- Login & Register with email/password
- JWT token-based authentication
- Automatic token refresh
- Protected routes with middleware

### Dashboard
- Overview with key metrics & charts
- Jobs feed with search & filtering
- Applications Kanban board (status tracking)
- Referrals management system
- Analytics with conversion metrics
- AI agent control panel
- Resume upload & management
- User settings & preferences

### State Management
- Zustand for user/auth state
- React Query for server state caching
- Axios interceptors for JWT handling
- Automatic error handling & redirects

### UI/UX
- Dark mode support with next-themes
- Responsive design (mobile, tablet, desktop)
- Smooth animations with Framer Motion
- Interactive charts with Recharts
- Component library with shadcn patterns
- Accessibility features

## API Integration

All API calls go through the centralized `lib/api.ts`:

```typescript
// Authenticated requests automatically include JWT token
// 401 responses automatically redirect to login
// Error handling standardized across app

// Example usage
import { jobsApi } from "@/lib/api";

const jobs = await jobsApi.list(0, 50, true); // skip, limit, remoteOnly
```

## Custom Hooks

```typescript
// useAuth - handles authentication
const { user, login, logout, register, isAuthenticated } = useAuth();

// useJobs - job queries
const { data, isLoading } = useJobs();
const { mutate: addJob } = useAddJob();

// useApplications - application CRUD
const { data: apps } = useApplications(status, skip, limit);
const { mutate: updateStatus } = useUpdateApplicationStatus();

// useResumes - resume upload
const { mutate: upload } = useUploadResume();

// useReferrals - referral management
const { data: referrals } = useReferrals();
const { mutate: createReferral } = useCreateReferral();
```

## Component Usage

```typescript
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export default function MyComponent() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Title</CardTitle>
      </CardHeader>
      <CardContent>
        <Button>Click me</Button>
        <Badge variant="success">Active</Badge>
      </CardContent>
    </Card>
  );
}
```

## Build & Deploy

```bash
# Build for production
npm run build

# Start production server
npm run start

# Export as static
npm run export
```

## Environment Setup

- **Node.js**: 18+ or 20+
- **Package Manager**: npm 9+ or yarn 4+
- **Python Backend**: Running on http://localhost:8000

## Troubleshooting

### API Connection Issues
- Ensure backend is running: `http://localhost:8000`
- Check `NEXT_PUBLIC_API_URL` in `.env.local`
- Clear browser cache and cookies

### Dark Mode Not Working
- Clear Next.js cache: `rm -rf .next`
- Rebuild: `npm run dev`

### Type Errors
- Ensure updated from backend schema
- Check `types/index.ts` matches API responses
- Run `npm run type-check`

## Performance

- Server-side rendering with Next.js
- Image optimization with next/image
- CSS-in-JS with Tailwind (zero runtime)
- Code splitting per route
- React Query caching strategy
- Debounced search/filters

## Browser Support

- Chrome/Edge (latest)
- Firefox (latest)
- Safari (latest)
- Mobile browsers (iOS Safari, Chrome Mobile)

## Contributing

1. Follow TypeScript strict mode
2. Use component library classes
3. Keep pages under 300 lines
4. Extract reusable logic to hooks
5. Test auth flows
6. Ensure dark mode works

## License

MIT - See LICENSE file
