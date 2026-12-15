%% PRUEBA_FINAL  Desafio del docente: posicion objetivo -> alcanzable? -> IK -> limites -> trayectoria
% Ejecutar:  >> prueba_final
% Pide una posicion (x, y, z) en mm. El programa:
%   1. determina si es alcanzable (giro de base, alcance de los eslabones, limites),
%   2. calcula la configuracion articular con la cinematica inversa,
%   3. verifica los limites articulares,
%   4. genera una trayectoria quintica desde la postura de reposo,
%   5. la anima y grafica posicion y velocidad articulares,
%   6. comprueba con la cinematica directa que el TCP llega al objetivo.
% Para ejecutarla en la simulacion de Webots: escribir el mismo punto en
% controllers/eezybot_demo/objetivo.txt y pulsar T en la vista 3D.

clearvars -except objetivo; clc; close all;
P = eezy_parametros();
if ~exist('objetivo', 'var')   % se puede definir antes:  >> objetivo = [150 60 90]; prueba_final
    objetivo = input('Posicion objetivo [x y z] en mm (por ejemplo [150 60 90]): ');
end
p = objetivo(:)' / 1000;
fprintf('\nObjetivo: (%.1f, %.1f, %.1f) mm\n', objetivo);

% 1-3. alcanzabilidad, cinematica inversa y limites
[q, ok, motivo] = eezy_inversa(p, P);
if ~ok
    giro = rad2deg(atan2(p(2), p(1)));
    fprintf('NO alcanzable: %s\n', motivo);
    if abs(giro) > 110
        fprintf('(ademas, la base tendria que girar %.1f grados y el limite es +/-110)\n', giro);
    end
    return
end
fprintf('Alcanzable.\nCinematica inversa: q1 = %.2f  q2 = %.2f  q3 = %.2f grados  (beta = %.2f)\n', ...
    rad2deg(q), rad2deg(q(2) + q(3)));
fprintf('Limites: q1 [-110, 110], q2 [35, 125], q3 [-160, -10], beta [-75, 35] -> OK\n');

% 4. trayectoria quintica desde el reposo
q0 = eezy_inversa([0.1200 -0.0019 0.1000], P);
T = max(1.5, 2.0 * max(abs(q - q0)));
t = (0:0.005:T)';
[s, sd] = eezy_perfil(t, T, 'quintica');
Q  = q0 + s * (q - q0);
QD = sd * (q - q0);
fprintf('Trayectoria quintica en el espacio articular: duracion %.2f s\n', T);
fprintf('Velocidad maxima: q1 = %.1f, q2 = %.1f, q3 = %.1f grados/s (limite del servo: 229 grados/s)\n', ...
    rad2deg(max(abs(QD))));

% 6. comprobacion con la cinematica directa
[~, ~, pf] = eezy_directa(Q(end,:), P);
fprintf('TCP final (cinematica directa): (%.2f, %.2f, %.2f) mm -> error %.4f mm\n', 1000*pf, 1000*norm(pf - p'));

% 5. animacion y graficas
figure('Name', 'Prueba final', 'Position', [80 80 1200 500]);
subplot(1, 2, 1);
plot3(objetivo(1), objetivo(2), objetivo(3), 'rx', 'MarkerSize', 14, 'LineWidth', 2); hold on
grid on; axis equal; xlim([-60 220]); ylim([-200 200]); zlim([0 190]); view(-135, 25);
xlabel('x (mm)'); ylabel('y (mm)'); zlabel('z (mm)');
hb = eezy_dibujar(Q(1,:), P);
Pc = zeros(numel(t), 3);
for i = 1:numel(t), [~, ~, pp] = eezy_directa(Q(i,:), P); Pc(i,:) = 1000*pp'; end
plot3(Pc(:,1), Pc(:,2), Pc(:,3), 'b:');
for i = 1:6:numel(t)
    eezy_dibujar(Q(i,:), P, hb); title(sprintf('t = %.2f s', t(i))); drawnow;
end
subplot(2, 2, 2); plot(t, rad2deg(Q), 'LineWidth', 1.5); grid on; ylabel('posicion (grados)');
legend('q1', 'q2', 'q3', 'Location', 'best'); title('Trayectoria quintica');
subplot(2, 2, 4); plot(t, rad2deg(QD), 'LineWidth', 1.5); grid on; ylabel('velocidad (grados/s)'); xlabel('t (s)');
