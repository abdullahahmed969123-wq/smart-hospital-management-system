import { lazy, Suspense, type ComponentType, type LazyExoticComponent } from 'react';
import { createBrowserRouter } from 'react-router-dom';
import ProtectRoute from '../components/layout/ProtectRoute';
import Loader from '../components/Loader';
import NotFound from '../pages/NotFound';
const Sidebar = lazy(() => import('../components/layout/Sidebar'));
const CreateProduct = lazy(() => import('../pages/CreateProduct'));
const Dashboard = lazy(() => import('../pages/Dashboard'));
const ProfilePage = lazy(() => import('../pages/ProfilePage'));
const SaleHistoryPage = lazy(() => import('../pages/SaleHistoryPage'));
const LoginPage = lazy(() => import('../pages/auth/LoginPage'));
const RegisterPage = lazy(() => import('../pages/auth/RegisterPage'));
const ProductManagePage = lazy(() => import('../pages/managements/ProductManagePage'));
const PurchaseManagementPage = lazy(() => import('../pages/managements/PurchaseManagementPage'));
const SaleManagementPage = lazy(() => import('../pages/managements/SaleManagementPage'));
const SellerManagementPage = lazy(() => import('../pages/managements/SellerManagementPage'));
const ChangePasswordPage = lazy(() => import('../pages/ChangePasswordPage'));
const EditProfilePage = lazy(() => import('../pages/EditProfilePage'));

const protectedPage = (Page: LazyExoticComponent<ComponentType>) => (
  <Suspense fallback={<Loader />}>
    <ProtectRoute>
      <Page />
    </ProtectRoute>
  </Suspense>
);

const publicPage = (Page: LazyExoticComponent<ComponentType>) => (
  <Suspense fallback={<Loader />}>
    <Page />
  </Suspense>
);

export const router = createBrowserRouter([
  {
    path: '/',
    element: (
      <Suspense fallback={<Loader />}>
        <Sidebar />
      </Suspense>
    ),
    children: [
      {
        path: '/',
        element: protectedPage(Dashboard),
      },
      {
        path: 'create-product',
        element: protectedPage(CreateProduct),
      },
      {
        path: 'profile',
        element: protectedPage(ProfilePage),
      },
      {
        path: 'products',
        element: protectedPage(ProductManagePage),
      },
      {
        path: 'sales',
        element: protectedPage(SaleManagementPage),
      },
      {
        path: 'sellers',
        element: protectedPage(SellerManagementPage),
      },
      {
        path: 'purchases',
        element: protectedPage(PurchaseManagementPage),
      },
      {
        path: 'sales-history',
        element: protectedPage(SaleHistoryPage),
      },
      {
        path: 'edit-profile',
        element: protectedPage(EditProfilePage),
      },
      {
        path: 'change-password',
        element: protectedPage(ChangePasswordPage),
      },
    ],
  },
  { path: '/login', element: publicPage(LoginPage) },
  { path: '/register', element: publicPage(RegisterPage) },
  { path: '*', element: <NotFound /> },
]);
