import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ArcoVue from '@arco-design/web-vue';
import ArcoVueIcon from '@arco-design/web-vue/es/icon';
import './style.css'
import '@arco-design/web-vue/dist/arco.css';
import './arco-theme-override.css'
import './assets/wired-elements-custom.css'
import App from './App.vue'
import router from './router'
import 'wired-elements'
import { useThemeStore } from './store/themeStore';
import { useLocaleStore } from './store/localeStore';
import { installLocaleAdapters } from './utils/installLocaleAdapters';

import * as monaco from 'monaco-editor'
import { loader } from '@guolao/vue-monaco-editor'
loader.config({ monaco })

async function bootstrap() {
  const app = createApp(App)
  const pinia = createPinia()

  app.use(pinia)
  app.use(ArcoVue);
  app.use(ArcoVueIcon);
  useThemeStore(pinia).initializeTheme();
  useLocaleStore(pinia).initializeLocale();
  installLocaleAdapters(pinia);

  // Portal SSO: 在挂载路由之前完成登录，避免守卫误判跳转
  const urlParams = new URLSearchParams(window.location.search);
  const portalToken = urlParams.get('portal_token');
  if (portalToken) {
    const { useAuthStore } = await import('./store/authStore');
    const authStore = useAuthStore(pinia);
    const ok = await authStore.ssoLogin(portalToken);
    if (ok) {
      const cleanUrl = window.location.pathname + (window.location.hash || '');
      window.history.replaceState({}, '', cleanUrl);
    } else {
      const portalUrl = import.meta.env.VITE_PORTAL_LOGIN_URL || 'http://localhost:3003';
      window.location.href = portalUrl + '?error=sso_failed';
      return;
    }
  }

  // 先完成 SSO 再注册路由（路由守卫读取 authStore 可感知登录状态）
  app.use(router)

  app.mount('#app')
}

bootstrap()
