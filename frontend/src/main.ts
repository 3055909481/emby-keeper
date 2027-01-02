import { createApp } from 'vue'
import { createPinia } from 'pinia'
import router, { preloadViews } from './router'
import App from './App.vue'
import './styles.css'

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.mount('#app')
// 首屏渲染完成后空闲预取其余页面分块, 后续切换页面无需再等待下载
preloadViews()
