document.addEventListener('DOMContentLoaded', function () {
    if (typeof initSidebarToggle === 'function') {
        initSidebarToggle();
    }

    if (typeof initUserDropdown === 'function') {
        initUserDropdown();
    }

    const modalEditar = document.getElementById('editarPerfilModal');
    const modalPassword = document.getElementById('cambiarPasswordModal');

    const editarBtn = document.getElementById('miPerfilEditarBtn');
    const cerrarEditarBtn = document.getElementById('cerrarEditarModal');
    const cancelarEditarBtn = document.getElementById('cancelarEditar');

    const cambiarPasswordBtn = document.getElementById('cambiarPasswordBtn');
    const cerrarPasswordBtn = document.getElementById('cerrarPasswordModal');
    const cancelarPasswordBtn = document.getElementById('cancelarPassword');

    const formEditarPerfil = document.getElementById('formEditarPerfil');
    const formCambiarPassword = document.getElementById('formCambiarPassword');

    if (editarBtn && modalEditar) {
        editarBtn.addEventListener('click', function () {
            modalEditar.classList.add('show');
        });
    }

    if (cerrarEditarBtn && modalEditar) {
        cerrarEditarBtn.addEventListener('click', function () {
            modalEditar.classList.remove('show');
        });
    }

    if (cancelarEditarBtn && modalEditar) {
        cancelarEditarBtn.addEventListener('click', function () {
            modalEditar.classList.remove('show');
        });
    }

    if (modalEditar) {
        modalEditar.addEventListener('click', function (e) {
            if (e.target === modalEditar) {
                modalEditar.classList.remove('show');
            }
        });
    }

    if (formEditarPerfil && modalEditar) {
        formEditarPerfil.addEventListener('submit', function (e) {
            e.preventDefault();

            const nombre = this.nombre.value;
            const correo = this.correo.value;

            const perfilNombre = document.getElementById('perfilNombre');
            const perfilNombreHeader = document.getElementById('perfilNombreHeader');
            const perfilCorreo = document.getElementById('perfilCorreo');
            const userName = document.querySelector('.user-name');

            if (perfilNombre) {
                perfilNombre.textContent = nombre;
            }

            if (perfilNombreHeader) {
                perfilNombreHeader.textContent = nombre;
            }

            if (perfilCorreo) {
                perfilCorreo.textContent = correo;
            }

            if (userName) {
                userName.textContent = nombre;
            }

            modalEditar.classList.remove('show');
            showNotification('Perfil actualizado correctamente', 'success');
        });
    }

    if (cambiarPasswordBtn && modalPassword) {
        cambiarPasswordBtn.addEventListener('click', function () {
            modalPassword.classList.add('show');
        });
    }

    if (cerrarPasswordBtn && modalPassword) {
        cerrarPasswordBtn.addEventListener('click', function () {
            modalPassword.classList.remove('show');
        });
    }

    if (cancelarPasswordBtn && modalPassword) {
        cancelarPasswordBtn.addEventListener('click', function () {
            modalPassword.classList.remove('show');
        });
    }

    if (modalPassword) {
        modalPassword.addEventListener('click', function (e) {
            if (e.target === modalPassword) {
                modalPassword.classList.remove('show');
            }
        });
    }

    if (formCambiarPassword && modalPassword) {
        formCambiarPassword.addEventListener('submit', function (e) {
            e.preventDefault();

            const nueva = this.passwordNueva.value;
            const confirmar = this.passwordConfirmar.value;

            if (nueva !== confirmar) {
                showNotification('Las contraseñas no coinciden', 'error');
                return;
            }

            if (nueva.length < 8) {
                showNotification('La contraseña debe tener mínimo 8 caracteres', 'error');
                return;
            }

            modalPassword.classList.remove('show');
            this.reset();
            showNotification('Contraseña actualizada correctamente', 'success');
        });
    }

});

function showNotification(message, type) {
    const notification = document.createElement('div');
    notification.className = 'toast-notification ' + (type === 'success' ? 'success' : 'error');

    if (type === 'success') {
        notification.innerHTML = '<i class="fas fa-check-circle"></i> ' + message;
    } else {
        notification.innerHTML = '<i class="fas fa-exclamation-circle"></i> ' + message;
    }

    document.body.appendChild(notification);

    setTimeout(function () {
        notification.style.animation = 'slideOut 0.3s ease forwards';
        setTimeout(function () {
            notification.remove();
        }, 300);
    }, 3000);
}
