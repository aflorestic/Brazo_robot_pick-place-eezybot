function G = eezy_grubler(P, mostrar)
%EEZY_GRUBLER  Movilidad del EEZYbotARM completo con el criterio de Grubler-Kutzbach.
%   G = eezy_grubler(P, mostrar)
%
%   Sistema completo: base fija + 11 cuerpos moviles + 14 pares de revolucion + 1 par de engranajes.
%     Espacial (Kutzbach):   M = 6(n-1) - 5 j1 - 4 j2
%     Plano (Grubler):       M = 3(n-1) - 2 j1 - j2
%   Los tres paralelogramos del brazo tienen todos sus ejes paralelos (lazos planos), por eso la
%   formula espacial da un valor negativo: cuenta 3 restricciones redundantes por cada lazo plano.
%   La movilidad real se obtiene por subsistemas (base + brazo plano + pinza plana) y se comprueba
%   numericamente con el rango del Jacobiano de las ecuaciones de cierre de los lazos.
if nargin < 1 || isempty(P), P = eezy_parametros(); end
if nargin < 2, mostrar = true; end

% ---------- eslabones (el 0 es el bastidor) ----------
G.eslabones = { ...
    'Base 010 (bastidor fijo)';
    'Torreta: plato 011 + torre 001 + 2 placas de servo 009';
    'Brazo principal 004';
    'Palanca 002';
    'Biela 003a (palanca 002 -> cola del 005)';
    'Brazo horizontal 005';
    'Triangulo 006';
    'Biela 003b (torre -> triangulo)';
    'Biela 003c (triangulo -> soporte de pinza)';
    'Soporte de pinza 012';
    'Dedo derecho 013 + engranaje 015';
    'Dedo izquierdo 014 + engranaje 016' };

% ---------- pares cinematicos: {nombre, eslabon a, eslabon b, tipo, grados de libertad f} ----------
G.pares = { ...
    'R1  giro de la base (servo q1)',        0,  1, 'R', 1;
    'R2  hombro S: torreta-004 (servo q2)',  1,  2, 'R', 1;
    'R3  hombro S: torreta-002 (servo q3)',  1,  3, 'R', 1;
    'R4  L: 002-003a',                       3,  4, 'R', 1;
    'R5  X: 003a-005',                       4,  5, 'R', 1;
    'R6  codo EL: 004-005',                  2,  5, 'R', 1;
    'R7  codo EL: 004-006',                  2,  6, 'R', 1;
    'R8  E: torreta-003b',                   1,  7, 'R', 1;
    'R9  D: 003b-006',                       7,  6, 'R', 1;
    'R10 C: 006-003c',                       6,  8, 'R', 1;
    'R11 G: 003c-012',                       8,  9, 'R', 1;
    'R12 F: 005-012',                        5,  9, 'R', 1;
    'R13 012-dedo derecho (servo q4)',       9, 10, 'R', 1;
    'R14 012-dedo izquierdo',                9, 11, 'R', 1;
    'E1  engranajes 015-016 (par superior)', 10, 11, 'E', 2 };

n  = numel(G.eslabones);                      % incluye el bastidor
f  = cell2mat(G.pares(:, 5));
j1 = sum(f == 1);                             % pares inferiores (1 GDL)
j2 = sum(f == 2);                             % pares superiores (2 GDL)
j  = j1 + j2;
G.n = n; G.j1 = j1; G.j2 = j2;
G.lazos = j - n + 1;                          % lazos independientes (Euler)

% ---------- Kutzbach espacial sobre todo el sistema ----------
G.M_espacial = 6*(n - 1) - 5*j1 - 4*j2;
G.redundantes = 3 * G.lazos;                  % 3 restricciones repetidas por lazo plano
G.M_corregida = G.M_espacial + G.redundantes;

% ---------- Grubler plano por subsistemas ----------
% a) base: cadena abierta de 1 par R (eje vertical)
G.M_base = 1;
% b) brazo plano con la torreta como bastidor: eslabones 1..9 y pares R2..R12
nb = 9; jb = 11;
G.M_brazo = 3*(nb - 1) - 2*jb;
% c) pinza plana con el soporte 012 como bastidor: 3 eslabones, 2 pares R, 1 par de engranajes
np = 3; jp1 = 2; jp2 = 1;
G.M_pinza = 3*(np - 1) - 2*jp1 - jp2;
G.M_total = G.M_base + G.M_brazo + G.M_pinza;

% ---------- comprobacion numerica: rango del Jacobiano de cierre de lazos del brazo ----------
% incognitas: angulo de cada cuerpo movil del brazo [004 002 003a 005 006 003b 003c 012]
p = P.pt;
lazos = { {p.S, p.L, 2; p.L, p.X, 3; p.X, p.EL, 4; p.EL, p.S, 1}, ...   % torreta-002-003a-005-004
          {p.S, p.E, 0; p.E, p.D, 6; p.D, p.EL, 5; p.EL, p.S, 1}, ...   % torreta-003b-006-004
          {p.EL, p.C, 5; p.C, p.G, 7; p.G, p.F, 8; p.F, p.EL, 4} };     % 006-003c-012-005
Jc = zeros(2*numel(lazos), 8);
G.cierre = zeros(1, numel(lazos));
for k = 1:numel(lazos)
    Lk = lazos{k};
    suma = [0 0];
    for s = 1:size(Lk, 1)
        v = Lk{s, 2} - Lk{s, 1};               % vector del segmento (x, z)
        suma = suma + v;
        c = Lk{s, 3};
        if c > 0                               % la torreta (0) no gira dentro del plano
            Jc(2*k-1:2*k, c) = Jc(2*k-1:2*k, c) + [-v(2); v(1)];   % d(R v)/d(theta) = [-vz; vx]
        end
    end
    G.cierre(k) = norm(suma);                  % debe ser ~0: el lazo cierra
end
G.rango = rank(Jc, 1e-9);
G.M_numerica = 8 - G.rango;

% longitudes de los lados de cada paralelogramo (mm)
lado = @(a, b) 1000 * norm(b - a);
G.paralelogramos = [lado(p.S, p.L),  lado(p.L, p.X),  lado(p.X, p.EL),  lado(p.EL, p.S);
                    lado(p.S, p.E),  lado(p.E, p.D),  lado(p.D, p.EL),  lado(p.EL, p.S);
                    lado(p.EL, p.C), lado(p.C, p.G),  lado(p.G, p.F),   lado(p.F, p.EL)];

if mostrar
    fprintf('Eslabones (n = %d, incluido el bastidor):\n', n);
    for i = 1:n, fprintf('  %2d  %s\n', i-1, G.eslabones{i}); end
    fprintf('Pares cinematicos (j1 = %d de 1 GDL, j2 = %d de 2 GDL):\n', j1, j2);
    for i = 1:size(G.pares, 1)
        fprintf('  %-40s eslabones %2d-%-2d  f = %d\n', G.pares{i,1}, G.pares{i,2}, G.pares{i,3}, G.pares{i,5});
    end
    fprintf('\nLazos cerrados independientes: L = j - n + 1 = %d - %d + 1 = %d\n', j, n, G.lazos);
    fprintf('Kutzbach espacial: M = 6(n-1) - 5 j1 - 4 j2 = 6(%d) - 5(%d) - 4(%d) = %d\n', n-1, j1, j2, G.M_espacial);
    fprintf('  -> negativo porque los %d lazos son planos: cada uno repite 3 restricciones (%d en total).\n', ...
        G.lazos, G.redundantes);
    fprintf('  -> movilidad corregida: M = %d + %d = %d\n', G.M_espacial, G.redundantes, G.M_corregida);
    fprintf('\nGrubler plano por subsistemas:\n');
    fprintf('  Base   (1 par R, cadena abierta)                  M = %d\n', G.M_base);
    fprintf('  Brazo  n = %d, j1 = %d:  M = 3(%d) - 2(%d)          = %d\n', nb, jb, nb-1, jb, G.M_brazo);
    fprintf('  Pinza  n = %d, j1 = %d, j2 = %d:  M = 3(%d) - 2(%d) - %d = %d\n', np, jp1, jp2, np-1, jp1, jp2, G.M_pinza);
    fprintf('  TOTAL  M = %d + %d + %d = %d GDL  (q1 base, q2 hombro, q3 codo, q4 pinza)\n', ...
        G.M_base, G.M_brazo, G.M_pinza, G.M_total);
    fprintf('\nComprobacion numerica (geometria real de Onshape):\n');
    fprintf('  cierre de los 3 lazos: %.2e  %.2e  %.2e m\n', G.cierre);
    fprintf('  rango del Jacobiano de cierre = %d  ->  M_brazo = 8 - %d = %d\n', G.rango, G.rango, G.M_numerica);
    fprintf('  lados de los paralelogramos (mm):\n');
    nombres = {'002-003a-005-004', 'torre-003b-006-004', '006-003c-012-005'};
    for k = 1:3
        fprintf('    %-20s %6.2f %6.2f %6.2f %6.2f\n', nombres{k}, G.paralelogramos(k, :));
    end
end
end
