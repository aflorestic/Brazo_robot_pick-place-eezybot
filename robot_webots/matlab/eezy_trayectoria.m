function [t, Q, QD, QDD] = eezy_trayectoria(puntos, tiempos, tipo, dt, P)
%EEZY_TRAYECTORIA  Trayectoria articular por puntos (para en cada punto).
%   [t, Q, QD, QDD] = eezy_trayectoria(puntos, tiempos, tipo, dt, P)
%     puntos  : N x 3, posiciones del TCP [x y z] en metros
%     tiempos : 1 x (N-1), duracion de cada tramo en segundos
%     tipo    : 'cubica' | 'quintica' | 'trapezoidal'
%   En cada tramo:  q(t) = q_ini + (q_fin - q_ini) * s(t)
if nargin < 4, dt = 0.005; end
if nargin < 5, P = eezy_parametros(); end
N = size(puntos, 1);
qs = zeros(N, 3);
for i = 1:N
    [qs(i,:), ok, motivo] = eezy_inversa(puntos(i,:), P);
    if ~ok
        error('punto %d no alcanzable: %s', i, motivo);
    end
end
t = []; Q = []; QD = []; QDD = [];
t0 = 0;
for i = 1:N-1
    T = tiempos(i);
    tt = (0:dt:T)';
    if i > 1, tt = tt(2:end); end
    [s, sd, sdd] = eezy_perfil(tt, T, tipo);
    dq = qs(i+1,:) - qs(i,:);
    t   = [t;   tt + t0];
    Q   = [Q;   qs(i,:) + s*dq];
    QD  = [QD;  sd*dq];
    QDD = [QDD; sdd*dq];
    t0 = t0 + T;
end
end
