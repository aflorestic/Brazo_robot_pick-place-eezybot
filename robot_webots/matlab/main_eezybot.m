%% MAIN_EEZYBOT  Modelo cinematico completo del EEZYbotARM MK1 (manipulador de 4 GDL)
% Proyecto de Unidad I - Diseno, modelado cinematico y simulacion de un manipulador de 4 GDL.
%
% Ejecutar en MATLAB (o GNU Octave) desde esta carpeta:   >> main_eezybot
% Sin toolboxes. Las figuras se guardan en la carpeta "figuras".
%
% Secciones:
%   0. Grados de libertad del sistema completo (Grubler-Kutzbach)
%   1. Parametros y tabla Denavit-Hartenberg
%   2. Matrices de transformacion (individuales y total)
%   3. Cinematica directa y su validacion (formula cerrada y datos de Webots)
%   4. Cinematica inversa (puntos de la tarea y comprobacion IK(FK(q)) = q)
%   5. Espacio de trabajo
%   6. Jacobiano y singularidades
%   7. Generacion de trayectorias (cubica, quintica, trapezoidal)
%   8. Animacion de la tarea Pick & Place

clear; clc; close all;
P = eezy_parametros();
carpeta = fullfile(fileparts(mfilename('fullpath')), 'figuras');
if ~exist(carpeta, 'dir'), mkdir(carpeta); end
guardar = @(nombre) print(gcf, fullfile(carpeta, nombre), '-dpng', '-r150');
diario = fullfile(carpeta, 'resultados.txt');
if exist(diario, 'file'), delete(diario); end
diary(diario);   % todo lo que se imprime queda guardado en figuras/resultados.txt

%% 0. Grados de libertad (Grubler-Kutzbach)
fprintf('=== 0. GRADOS DE LIBERTAD (GRUBLER-KUTZBACH) ===\n');
G = eezy_grubler(P, true);
fprintf('\n');

%% 1. Parametros y tabla DH
fprintf('=== 1. PARAMETROS (mm) ===\n');
fprintf('d1 = %.1f   L1 = %.1f   L2 = %.1f   a4 = %.2f   phi4 = %.2f grados   d4 = %.2f\n', ...
    1000*P.d1, 1000*P.L1, 1000*P.L2, 1000*P.a4, rad2deg(P.phi4), 1000*P.d4);
fprintf('\nTabla DH simbolica:\n');
fprintf('  i |   theta_i            |  d_i   |  a_i   | alpha_i\n');
fprintf('  1 |   q1                 |  d1    |  0     |  90\n');
fprintf('  2 |   q2                 |  0     |  L1    |  0\n');
fprintf('  3 |   q3                 |  0     |  L2    |  0\n');
fprintf('  4 |   -(q2+q3) + phi4    |  d4    |  a4    |  0   (pasiva: paralelogramo)\n');
DH = eezy_dh(P.home, P);
fprintf('\nTabla DH en la postura inicial (grados y mm):\n');
for i = 1:4
    fprintf('  %d | %9.3f | %7.3f | %7.3f | %5.1f\n', i, rad2deg(DH(i,1)), 1000*DH(i,2), 1000*DH(i,3), rad2deg(DH(i,4)));
end

%% 2. Matrices de transformacion
fprintf('\n=== 2. MATRICES DE TRANSFORMACION (postura inicial) ===\n');
[T04, Ts] = eezy_directa(P.home, P);
for i = 1:4
    A = eezy_matriz_dh(DH(i,1), DH(i,2), DH(i,3), DH(i,4));
    fprintf('\nA%d (de {%d} a {%d}):\n', i, i-1, i); disp(round(A*1e4)/1e4);
end
fprintf('Matriz total 0T4:\n'); disp(round(T04*1e4)/1e4);
fprintf('TCP en la postura inicial: (%.1f, %.1f, %.1f) mm\n', 1000*T04(1:3,4));

% Matrices simbolicas (solo si esta disponible la Symbolic Math Toolbox)
if true   % solo funciona si esta instalada la Symbolic Math Toolbox (si no, se omite)
    try
        syms q1 q2 q3 real
        syms d1 L1 L2 a4 d4 phi4 real
        Asym = @(th, d, a, al) [cos(th), -sin(th)*cos(al), sin(th)*sin(al), a*cos(th);
                                sin(th),  cos(th)*cos(al), -cos(th)*sin(al), a*sin(th);
                                0, sin(al), cos(al), d; 0 0 0 1];
        Tsym = simplify(Asym(q1, d1, 0, sym(pi)/2) * Asym(q2, 0, L1, 0) * Asym(q3, 0, L2, 0) * ...
                        Asym(-(q2+q3)+phi4, d4, a4, 0));
        fprintf('\n0T4 simbolica:\n'); disp(Tsym);
    catch
    end
end

%% 3. Cinematica directa y validacion
fprintf('\n=== 3. CINEMATICA DIRECTA ===\n');
rand('seed', 1);   % semilla fija (compatible con MATLAB y Octave)
emax = 0;
for k = 1:2000
    q = [P.lim.q1(1) + diff(P.lim.q1)*rand, P.lim.q2(1) + diff(P.lim.q2)*rand, 0];
    b = P.lim.beta(1) + diff(P.lim.beta)*rand;  q(3) = b - q(2);
    [~, ~, p1] = eezy_directa(q, P);
    emax = max(emax, max(abs(p1 - eezy_directa_cerrada(q, P))));
end
fprintf('DH frente a formula cerrada (2000 configuraciones): error maximo = %.2e m\n', emax);

% validacion con las posiciones medidas en Webots (si existe el archivo)
archivo = fullfile(fileparts(mfilename('fullpath')), '..', 'analisis', 'datos', 'validacion_webots.csv');
if exist(archivo, 'file')
    V = dlmread(archivo, ',', 1, 0);   % q1 q2 q3 beta xm ym zm xw yw zw err (grados y mm)
    fprintf('\nValidacion con Webots:\n   q1     q2      q3   |   TCP modelo MATLAB (mm)  |   TCP Webots (mm)        | error (mm)\n');
    for i = 1:size(V, 1)
        q = deg2rad(V(i, 1:3));
        [~, ~, p] = eezy_directa(q, P);
        e = norm(1000*p' - V(i, 8:10));
        fprintf('%6.1f %6.1f %7.1f | (%6.1f, %6.1f, %6.1f) | (%6.1f, %6.1f, %6.1f) | %.3f\n', ...
            V(i,1:3), 1000*p, V(i,8:10), e);
    end
end

% configuraciones de ejemplo
figure('Name', 'Configuraciones', 'Position', [50 50 1100 650]);
confs = {P.home, 'Inicial (Onshape)'; eezy_inversa([0.1444 0.0370 0.050], P), 'Recoger en A';
         eezy_inversa([0.1047 -0.1074 0.052], P), 'Entregar en B'; eezy_inversa([0.150 0.060 0.090], P), 'Objetivo (150, 60, 90)';
         deg2rad([0 30 -12]), 'Casi extendido'; deg2rad([0 120 -155]), 'Muy plegado'};
for i = 1:size(confs, 1)
    subplot(2, 3, i);
    eezy_dibujar(confs{i,1}, P);
    [~, ~, p] = eezy_directa(confs{i,1}, P);
    title(sprintf('%s\nTCP = (%.0f, %.0f, %.0f) mm', confs{i,2}, 1000*p), 'FontSize', 9);
    axis equal; grid on; xlim([-60 220]); ylim([-150 200]); zlim([0 190]); view(35, 20);
    xlabel('x (mm)'); ylabel('y (mm)'); zlabel('z (mm)');
end
guardar('m01_configuraciones.png');

%% 4. Cinematica inversa
fprintf('\n=== 4. CINEMATICA INVERSA ===\n');
puntos = {[0.1444 0.0370 0.050], 'Recoger en A'; [0.1047 -0.1074 0.052], 'Entregar en B';
          [0.1444 0.0370 0.090], 'Sobre A (aproximacion)'; [0.1047 -0.1074 0.095], 'Sobre B (aproximacion)';
          [0.150 0.060 0.090], 'Ejemplo (150, 60, 90)'; [0.250 0 0.100], 'Lejos (250, 0, 100)';
          [-0.100 -0.100 0.080], 'Detras (-100, -100, 80)'; [0.060 0 0.200], 'Muy alto (60, 0, 200)'};
for i = 1:size(puntos, 1)
    [q, ok, motivo] = eezy_inversa(puntos{i,1}, P);
    if ok
        [~, ~, p] = eezy_directa(q, P);
        fprintf('%-24s q = (%7.2f, %6.2f, %8.2f) grados  -> FK = (%.1f, %.1f, %.1f) mm\n', ...
            puntos{i,2}, rad2deg(q), 1000*p);
    else
        fprintf('%-24s NO alcanzable: %s\n', puntos{i,2}, motivo);
    end
end
emax = 0; n = 0;
for k = 1:2000
    q = [P.lim.q1(1) + diff(P.lim.q1)*rand, P.lim.q2(1) + diff(P.lim.q2)*rand, 0];
    b = P.lim.beta(1) + diff(P.lim.beta)*rand;  q(3) = b - q(2);
    if ~eezy_limites(q, P), continue; end
    [~, ~, p] = eezy_directa(q, P);
    [qi, ok] = eezy_inversa(p, P);
    if ok, n = n + 1; emax = max(emax, max(abs(qi - q))); end
end
fprintf('IK(FK(q)) - q en %d configuraciones: error maximo = %.2e rad\n', n, emax);

%% 5. Espacio de trabajo
fprintf('\n=== 5. ESPACIO DE TRABAJO ===\n');
[Q2, B] = meshgrid(linspace(P.lim.q2(1), P.lim.q2(2), 140), linspace(P.lim.beta(1), P.lim.beta(2), 140));
Q3 = B - Q2;
k = Q3 >= P.lim.q3(1) & Q3 <= P.lim.q3(2);
Q2 = Q2(k); Q3 = Q3(k);
r = P.L1*cos(Q2) + P.L2*cos(Q2+Q3) + P.offx;
z = P.d1 + P.L1*sin(Q2) + P.L2*sin(Q2+Q3) + P.offz;
fprintf('Alcance radial: %.1f a %.1f mm   altura: %.1f a %.1f mm   giro de base: +/-110 grados\n', ...
    1000*min(r), 1000*max(r), 1000*min(z), 1000*max(z));
figure('Name', 'Espacio de trabajo', 'Position', [60 60 1200 480]);
subplot(1, 3, 1);
th = linspace(0, 2*pi, 300);
fill(1000*P.offx + 160*cos(th), 1000*(P.d1 + P.offz) + 160*sin(th), [0.92 0.92 0.92], 'EdgeColor', 'none'); hold on
plot(1000*r, 1000*z, '.', 'Color', [0.08 0.4 0.75], 'MarkerSize', 4);
plot([-120 230], [0 0], 'Color', [0.55 0.43 0.39], 'LineWidth', 2);
axis equal; grid on; xlabel('r (mm)'); ylabel('z (mm)');
title('Seccion en el plano del brazo'); legend('solo por longitud', 'con limites', 'mesa', 'Location', 'southwest');
subplot(1, 3, 2);
a = linspace(P.lim.q1(1), P.lim.q1(2), 200);
fill([1000*min(r)*cos(a), 1000*max(r)*cos(fliplr(a))], [1000*min(r)*sin(a), 1000*max(r)*sin(fliplr(a))], ...
     [0.75 0.85 0.97], 'EdgeColor', [0.08 0.4 0.75]); hold on
plot(0, 0, 'ks', 'MarkerFaceColor', 'k');
axis equal; grid on; xlabel('x (mm)'); ylabel('y (mm)'); title('Planta (q1 en [-110, 110] grados)');
subplot(1, 3, 3);
idx = 1:7:numel(r);
for a = linspace(P.lim.q1(1), P.lim.q1(2), 21)
    scatter3(1000*r(idx)*cos(a), 1000*r(idx)*sin(a), 1000*z(idx), 2, 1000*z(idx), 'filled'); hold on
end
grid on; axis equal; view(-120, 25); xlabel('x (mm)'); ylabel('y (mm)'); zlabel('z (mm)'); title('Espacio de trabajo 3D');
guardar('m02_espacio_trabajo.png');

%% 6. Jacobiano y singularidades
fprintf('\n=== 6. JACOBIANO Y SINGULARIDADES ===\n');
[J, dJ] = eezy_jacobiano(P.home, P);
fprintf('J en la postura inicial:\n'); disp(round(J*1e5)/1e5);
r0 = P.L1*cos(P.home(2)) + P.L2*cos(P.home(2)+P.home(3)) + P.offx;
fprintf('det J = %.4e m^3   (formula -L1*L2*sin(q3)*r = %.4e)   cond = %.1f\n', ...
    dJ, -P.L1*P.L2*sin(P.home(3))*r0, cond(J));
% comprobacion con derivadas numericas
h = 1e-6; Jn = zeros(3);
for i = 1:3
    e = zeros(1,3); e(i) = h;
    Jn(:,i) = (eezy_directa_cerrada(P.home + e, P) - eezy_directa_cerrada(P.home - e, P)) / (2*h);
end
fprintf('Diferencia con el Jacobiano numerico: %.2e\n', max(abs(J(:) - Jn(:))));
fprintf('\nAcercamiento a la singularidad de codo extendido (q2 = 30, TCP a 20 mm/s hacia delante):\n');
fprintf('    q3   |   det J    | cond  | dq2/dt (grados/s) | dq3/dt (grados/s)\n');
for q3g = [-90 -30 -12 -5 -1]
    q = deg2rad([0 30 q3g]);
    [J, dJ] = eezy_jacobiano(q, P);
    qd = rad2deg(J \ [0.02; 0; 0]);
    fprintf('  %5.0f  | %.3e  | %5.1f | %10.1f        | %10.1f\n', q3g, dJ, cond(J), qd(2), qd(3));
end
figure('Name', 'Jacobiano', 'Position', [70 70 1100 450]);
subplot(1, 2, 1);
wv = zeros(size(Q2));
for i = 1:numel(Q2), [~, ~, wv(i)] = eezy_jacobiano([0 Q2(i) Q3(i)], P); end
scatter(1000*r, 1000*z, 6, 1e6*wv, 'filled'); colormap(hot); colorbar;
axis equal; grid on; xlabel('r (mm)'); ylabel('z (mm)'); title('Manipulabilidad |det J| (cm^3/rad^3)');
subplot(1, 2, 2);
q3s = deg2rad(linspace(-90, -0.5, 300)); qd = zeros(numel(q3s), 3);
for i = 1:numel(q3s), qd(i,:) = abs(rad2deg(eezy_jacobiano([0 deg2rad(30) q3s(i)], P) \ [0.02; 0; 0]))'; end
semilogy(rad2deg(q3s), qd(:,2), 'r', rad2deg(q3s), qd(:,3), 'g', 'LineWidth', 1.5); hold on
plot([-90 0], rad2deg(4)*[1 1], 'k--');
grid on; xlabel('q3 (grados), 0 = codo extendido'); ylabel('velocidad articular necesaria (grados/s)');
legend('|dq2/dt|', '|dq3/dt|', 'limite del servo (4 rad/s)', 'Location', 'northwest');
title('Singularidad de codo extendido');
guardar('m03_jacobiano_singularidad.png');

%% 7. Generacion de trayectorias
fprintf('\n=== 7. TRAYECTORIAS ===\n');
puntos = [0.1200 -0.0019 0.1000;    % inicial (reposo)
          0.1444  0.0370 0.0900;    % sobre A
          0.1444  0.0370 0.0500;    % agarre en A
          0.1444  0.0370 0.0950;    % sobre A
          0.1047 -0.1074 0.0950;    % sobre B
          0.1047 -0.1074 0.0520;    % entrega en B (objetivo)
          0.1047 -0.1074 0.0900;    % sobre B
          0.1200 -0.0019 0.1000];   % final (reposo)
tiempos = [1.0 0.8 0.8 1.6 0.8 0.8 1.2];
tipos = {'cubica', 'quintica', 'trapezoidal'};
colores = [0.12 0.47 0.71; 0.84 0.15 0.16; 0.17 0.63 0.17];
figure('Name', 'Perfiles', 'Position', [80 80 1100 330]);
tt = linspace(0, 2, 400);
for k = 1:3
    [s, sd, sdd] = eezy_perfil(tt, 2, tipos{k});
    subplot(1,3,1); plot(tt, s,   'Color', colores(k,:), 'LineWidth', 1.5); hold on; grid on; title('s(t)');
    subplot(1,3,2); plot(tt, sd,  'Color', colores(k,:), 'LineWidth', 1.5); hold on; grid on; title('ds/dt');
    subplot(1,3,3); plot(tt, sdd, 'Color', colores(k,:), 'LineWidth', 1.5); hold on; grid on; title('d^2s/dt^2');
end
subplot(1,3,1); legend(tipos, 'Location', 'southeast'); xlabel('t (s)');
guardar('m04_perfiles.png');

fprintf('Perfil       | v max q1/q2/q3 (grados/s) | a max q1/q2/q3 (grados/s^2) | a(t=0)\n');
R = struct();
for k = 1:3
    [t, Q, QD, QDD] = eezy_trayectoria(puntos, tiempos, tipos{k}, 0.005, P);
    R.(tipos{k}) = struct('t', t, 'Q', Q, 'QD', QD, 'QDD', QDD);
    fprintf('%-12s | %6.1f %6.1f %6.1f        | %6.1f %6.1f %6.1f          | %.1f\n', tipos{k}, ...
        rad2deg(max(abs(QD))), rad2deg(max(abs(QDD))), rad2deg(max(abs(QDD(1,:)))));
end
figure('Name', 'Trayectoria articular', 'Position', [90 90 1000 750]);
nombres = {'q1', 'q2', 'q3'};
for j = 1:3
    subplot(3,1,1); plot(R.quintica.t, rad2deg(R.quintica.Q(:,j)), 'Color', colores(j,:), 'LineWidth', 1.5); hold on
    plot(R.cubica.t, rad2deg(R.cubica.Q(:,j)), '--', 'Color', colores(j,:));
    subplot(3,1,2); plot(R.quintica.t, rad2deg(R.quintica.QD(:,j)), 'Color', colores(j,:), 'LineWidth', 1.5); hold on
    plot(R.cubica.t, rad2deg(R.cubica.QD(:,j)), '--', 'Color', colores(j,:));
    subplot(3,1,3); plot(R.quintica.t, rad2deg(R.quintica.QDD(:,j)), 'Color', colores(j,:), 'LineWidth', 1.5); hold on
    plot(R.cubica.t, rad2deg(R.cubica.QDD(:,j)), '--', 'Color', colores(j,:));
end
subplot(3,1,1); ylabel('posicion (grados)'); grid on; title('Pick & Place: quintica (continua) y cubica (discontinua)');
legend('q1 quintica', 'q1 cubica', 'q2 quintica', 'q2 cubica', 'q3 quintica', 'q3 cubica', 'Location', 'eastoutside');
subplot(3,1,2); ylabel('velocidad (grados/s)'); grid on;
subplot(3,1,3); ylabel('aceleracion (grados/s^2)'); xlabel('t (s)'); grid on;
guardar('m05_trayectoria_articular.png');

figure('Name', 'Trayectoria cartesiana', 'Position', [100 100 700 550]);
Pc = zeros(numel(R.quintica.t), 3);
for i = 1:numel(R.quintica.t), [~, ~, p] = eezy_directa(R.quintica.Q(i,:), P); Pc(i,:) = 1000*p'; end
plot3(Pc(:,1), Pc(:,2), Pc(:,3), 'b', 'LineWidth', 2); hold on
plot3(1000*puntos(:,1), 1000*puntos(:,2), 1000*puntos(:,3), 'o--', 'Color', [0.6 0.6 0.6], 'MarkerFaceColor', [0.94 0.42 0]);
grid on; axis equal; view(-140, 28); xlabel('x (mm)'); ylabel('y (mm)'); zlabel('z (mm)');
title('Trayectoria del efector final (TCP)'); legend('TCP (quintica articular)', 'puntos de paso');
guardar('m06_trayectoria_cartesiana.png');

%% 8. Animacion de la tarea
fprintf('\n=== 8. ANIMACION ===\n');
figure('Name', 'Animacion Pick & Place', 'Position', [120 120 700 600]);
plot3(Pc(:,1), Pc(:,2), Pc(:,3), ':', 'Color', [0.5 0.5 0.5]); hold on
for c = [144.4 37.0; 104.7 -107.4]'
    patch(c(1) + [-20 20 20 -20], c(2) + [-20 -20 20 20], [44 44 44 44], [0.8 0.8 0.8]);
end
grid on; axis equal; xlim([-40 220]); ylim([-160 120]); zlim([0 190]); view(-140, 25);
xlabel('x (mm)'); ylabel('y (mm)'); zlabel('z (mm)');
hb = eezy_dibujar(R.quintica.Q(1,:), P);
for i = 1:8:numel(R.quintica.t)
    eezy_dibujar(R.quintica.Q(i,:), P, hb);
    title(sprintf('Pick & Place  t = %.2f s', R.quintica.t(i)));
    drawnow;
end
fprintf('Listo. Figuras y resultados guardados en: %s\n', carpeta);
diary off
