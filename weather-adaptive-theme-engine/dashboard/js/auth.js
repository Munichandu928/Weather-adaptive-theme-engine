/**
 * Authentication modal controller (Login, Register, Logout).
 */
(function (root) {
  'use strict';

  function initAuth({ onAuthChange, toast }) {
    const modal = document.getElementById('authModal');
    const closeBtn = document.getElementById('closeAuthBtn');
    const tabLogin = document.getElementById('authTabLogin');
    const tabRegister = document.getElementById('authTabRegister');
    const loginForm = document.getElementById('loginForm');
    const registerForm = document.getElementById('registerForm');
    const loginError = document.getElementById('loginError');
    const regError = document.getElementById('regError');
    const title = document.getElementById('authModalTitle');
    const headerSlot = document.getElementById('authHeaderSlot');

    function setTab(mode) {
      const isLogin = mode === 'login';
      tabLogin.classList.toggle('active', isLogin);
      tabRegister.classList.toggle('active', !isLogin);
      loginForm.style.display = isLogin ? 'grid' : 'none';
      registerForm.style.display = isLogin ? 'none' : 'grid';
      title.textContent = isLogin ? 'Sign In' : 'Create Account';
      loginError.style.display = 'none';
      regError.style.display = 'none';
    }

    function open(mode = 'login') {
      setTab(mode);
      modal.classList.add('open');
    }

    function close() {
      modal.classList.remove('open');
    }

    function renderHeaderUser(user) {
      if (!user) {
        headerSlot.innerHTML = `<button id="openAuthBtn" class="wate-btn wate-btn--sm" type="button">Sign In</button>`;
        document.getElementById('openAuthBtn').addEventListener('click', () => open('login'));
        return;
      }
      headerSlot.innerHTML = `
        <div style="display:flex;align-items:center;gap:0.45rem;">
          <span class="wate-pill wate-pill--ok">${user.username}</span>
          <button id="logoutBtn" class="wate-btn wate-btn--ghost wate-btn--sm" type="button">Logout</button>
        </div>
      `;
      document.getElementById('logoutBtn').addEventListener('click', async () => {
        try {
          await root.WateApi.logout();
        } catch {
          // still clear local token
        }
        root.WateApi.setToken('');
        renderHeaderUser(null);
        toast('Signed out and active token revoked.');
        onAuthChange(null);
      });
    }

    tabLogin.addEventListener('click', () => setTab('login'));
    tabRegister.addEventListener('click', () => setTab('register'));
    closeBtn.addEventListener('click', close);
    modal.addEventListener('click', (e) => {
      if (e.target === modal) close();
    });

    loginForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      loginError.style.display = 'none';
      const identifier = document.getElementById('loginIdentifier').value.trim();
      const password = document.getElementById('loginPassword').value;
      try {
        const res = await root.WateApi.login({ identifier, password });
        root.WateApi.setToken(res.token);
        renderHeaderUser(res.user);
        close();
        loginForm.reset();
        toast(`Welcome back, ${res.user.username}!`);
        onAuthChange(res.user);
      } catch (err) {
        loginError.textContent = err.message;
        loginError.style.display = 'block';
      }
    });

    registerForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      regError.style.display = 'none';
      const username = document.getElementById('regUsername').value.trim();
      const email = document.getElementById('regEmail').value.trim();
      const password = document.getElementById('regPassword').value;
      try {
        const res = await root.WateApi.register({ username, email, password });
        root.WateApi.setToken(res.token);
        renderHeaderUser(res.user);
        close();
        registerForm.reset();
        toast(`Account created for ${res.user.username}!`);
        onAuthChange(res.user);
      } catch (err) {
        regError.textContent = err.message;
        regError.style.display = 'block';
      }
    });

    renderHeaderUser(null);

    return {
      open,
      close,
      renderHeaderUser,
    };
  }

  root.WateAuth = { initAuth };
})(window);
