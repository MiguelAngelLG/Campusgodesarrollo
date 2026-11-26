// Campus Go: utilidades compartidas por todas las páginas.
//   CampusGo.aviso(texto, tipo)        aviso flotante breve ('ok' o 'error')
//   CampusGo.sincronizarCarrito()      avisa al servidor qué hay en el carrito (hecho volátil R24/R25)
//   Favoritos: los formularios .js-favorito se alternan sin recargar ni perder el lugar en la página.
window.CampusGo = (() => {
    let contenedor = null;
    const CLAVE_CARRITO = 'campusgo_cart';
    const CLAVE_SINCRONIZADO = 'campusgo_cart_sincronizado';

    function csrf() {
        const campo = document.querySelector('input[name=csrfmiddlewaretoken]');
        if (campo) return campo.value;
        const cookie = document.cookie.split('; ').find(c => c.startsWith('csrftoken='));
        return cookie ? cookie.split('=')[1] : '';
    }

    // El carrito vive en sessionStorage; el sistema experto lo usa como hecho volátil, así que
    // se manda al servidor (solo los ids) cada vez que cambia. Si falla, la tienda sigue igual.
    function sincronizarCarrito() {
        let ids = [];
        try {
            ids = JSON.parse(sessionStorage.getItem(CLAVE_CARRITO) || '[]').map(p => parseInt(p.id, 10)).filter(Number.isInteger);
        } catch (error) { ids = []; }
        const firma = JSON.stringify([...new Set(ids)].sort((a, b) => a - b));
        const url = document.body.dataset.sincronizarCarrito;
        if (!url || sessionStorage.getItem(CLAVE_SINCRONIZADO) === firma) return;
        fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf() },
            body: JSON.stringify({ ids: JSON.parse(firma) }),
        }).then(r => { if (r.ok) sessionStorage.setItem(CLAVE_SINCRONIZADO, firma); }).catch(() => {});
    }
    document.addEventListener('DOMContentLoaded', sincronizarCarrito);

    function aviso(texto, tipo = 'ok') {
        if (!contenedor) {
            contenedor = document.createElement('div');
            contenedor.className = 'avisos';
            contenedor.setAttribute('role', 'status');
            contenedor.setAttribute('aria-live', 'polite');
            document.body.appendChild(contenedor);
        }
        const elemento = document.createElement('div');
        elemento.className = 'aviso aviso-' + tipo;
        elemento.textContent = texto;
        contenedor.appendChild(elemento);
        setTimeout(() => elemento.classList.add('saliendo'), 2200);
        setTimeout(() => elemento.remove(), 2600);
    }

    document.addEventListener('submit', async evento => {
        const formulario = evento.target.closest('form.js-favorito');
        if (!formulario) return;
        evento.preventDefault();

        const boton = formulario.querySelector('button');
        boton.disabled = true;
        try {
            const respuesta = await fetch(formulario.dataset.alternar, {
                method: 'POST',
                body: new FormData(formulario),
                headers: { 'X-Requested-With': 'fetch' },
            });
            if (!respuesta.ok) throw new Error(respuesta.status);
            const { favorito } = await respuesta.json();

            // El mismo producto puede aparecer dos veces (recomendados y catálogo): se actualizan todos.
            document.querySelectorAll(`form.js-favorito[data-alternar="${formulario.dataset.alternar}"] button`).forEach(b => {
                b.classList.toggle('activo', favorito);
                b.setAttribute('aria-pressed', favorito);
                b.title = favorito ? 'Quitar de favoritos' : 'Agregar a favoritos';
            });
            aviso(favorito ? 'Agregado a favoritos ❤️' : 'Quitado de favoritos');
        } catch (error) {
            aviso('No se pudo actualizar el favorito. Inténtalo de nuevo.', 'error');
        } finally {
            boton.disabled = false;
        }
    });

    return { aviso, sincronizarCarrito };
})();
