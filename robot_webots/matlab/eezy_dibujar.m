function h = eezy_dibujar(q, P, h)
%EEZY_DIBUJAR  Dibuja el brazo en 3D (base, eslabones, pinza y TCP) para la configuracion q.
%   h = eezy_dibujar(q, P)      crea el dibujo
%   h = eezy_dibujar(q, P, h)   lo actualiza (para animaciones)
if nargin < 2 || isempty(P), P = eezy_parametros(); end
[~, Ts] = eezy_directa(q, P);
O = [zeros(3,1), squeeze(Ts(1:3, 4, :))] * 1000;   % origenes de {0}..{4} en mm
if nargin < 3
    hold on
    h.base   = plot3(O(1,1:2), O(2,1:2), O(3,1:2), '-', 'Color', [0.2 0.2 0.2], 'LineWidth', 8);
    h.brazo  = plot3(O(1,2:4), O(2,2:4), O(3,2:4), '-o', 'Color', [0.08 0.4 0.75], 'LineWidth', 5, ...
                     'MarkerFaceColor', 'w', 'MarkerSize', 6);
    h.pinza  = plot3(O(1,4:5), O(2,4:5), O(3,4:5), '-', 'Color', [0.94 0.42 0], 'LineWidth', 4);
    h.tcp    = plot3(O(1,5), O(2,5), O(3,5), 'p', 'Color', [0.94 0.42 0], 'MarkerSize', 14, ...
                     'MarkerFaceColor', [0.94 0.42 0]);
else
    set(h.base,  'XData', O(1,1:2), 'YData', O(2,1:2), 'ZData', O(3,1:2));
    set(h.brazo, 'XData', O(1,2:4), 'YData', O(2,2:4), 'ZData', O(3,2:4));
    set(h.pinza, 'XData', O(1,4:5), 'YData', O(2,4:5), 'ZData', O(3,4:5));
    set(h.tcp,   'XData', O(1,5),   'YData', O(2,5),   'ZData', O(3,5));
end
end
