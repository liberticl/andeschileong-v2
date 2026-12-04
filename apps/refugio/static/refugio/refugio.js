/* ==========================================================================
   refugio.js — Módulo Refugio Ciclista

   Solo lo público: el refresco del contador de la tarjeta de /recursos/.
   El resto de la consola funciona sin JavaScript a propósito: en la puerta
   del refugio hay una fila de gente y el volunteer no está para esperar
   que una página cargue.
   ========================================================================== */

(function () {
    'use strict';

    var tarjeta = document.getElementById('refugio-vivo');
    if (!tarjeta) {
        return;
    }

    var modo = tarjeta.dataset.modo;
    if (modo !== 'minuto') {
        // En modo manual el número es el último dato conocido: no tiene
        // sentido pedirlo otra vez.
        return;
    }

    var url = tarjeta.dataset.url;
    if (!url) {
        return;
    }

    function aplicar(datos) {
        Object.keys(datos).forEach(function (clave) {
            var campo = tarjeta.querySelector('[data-campo="' + clave + '"]');
            if (campo && datos[clave] !== null && datos[clave] !== undefined) {
                campo.textContent = datos[clave];
            }
        });

        if (datos.actualizado_en) {
            var pie = tarjeta.querySelector('[data-campo="pie"]');
            if (pie) {
                var fecha = new Date(datos.actualizado_en);
                if (!isNaN(fecha.getTime())) {
                    pie.textContent = 'Actualizado: ' + fecha.toLocaleString(
                        'es-CL', {day: '2-digit', month: '2-digit',
                                   hour: '2-digit', minute: '2-digit'});
                }
            }
        }
    }

    function refrescar() {
        fetch(url, {headers: {'X-Requested-With': 'XMLHttpRequest'}})
            .then(function (r) { return r.json(); })
            .then(function (datos) {
                if (datos && datos.activo) {
                    aplicar(datos);
                }
            })
            .catch(function () {
                // Si el refresco falla, se conserva el último valor que se
                // tenía en pantalla: es mejor un dato viejo que un hueco.
            });
    }

    // Un minuto, como dice el modo "en vivo".
    setInterval(refrescar, 60000);
})();
