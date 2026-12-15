function [q, ok, motivo] = eezy_inversa(p, P)
%EEZY_INVERSA  Cinematica inversa geometrica (solucion "codo arriba") con comprobacion de limites.
%   [q, ok, motivo] = eezy_inversa([x y z], P)
%     q      : [q1 q2 q3] en radianes (NaN si no hay solucion)
%     ok     : true si el punto es alcanzable y respeta los limites
%     motivo : texto que explica el resultado
if nargin < 2, P = eezy_parametros(); end
x = p(1); y = p(2); z = p(3);
q = [NaN NaN NaN];

% Paso 1: giro de la base (el TCP esta desplazado d4 del plano del brazo)
r2 = x^2 + y^2 - P.d4^2;
if r2 < 0
    ok = false; motivo = 'el punto esta dentro del desfase lateral de la pinza'; return
end
r  = sqrt(r2);
q1 = atan2(y, x) - atan2(-P.d4, r);

% Paso 2: punto de muneca (union 005-pinza) relativo al hombro
u = r - P.offx;
v = z - P.offz - P.d1;
D = hypot(u, v);
if D > P.L1 + P.L2
    ok = false;
    motivo = sprintf('fuera de alcance: hace falta %.1f mm y el brazo llega a %.1f mm', 1000*D, 1000*(P.L1+P.L2));
    return
end
if D < abs(P.L1 - P.L2) + 1e-6
    ok = false; motivo = 'demasiado cerca del hombro'; return
end

% Paso 3: codo (teorema del coseno), rama codo arriba
c3 = (D^2 - P.L1^2 - P.L2^2) / (2*P.L1*P.L2);
s3 = -sqrt(max(0, 1 - c3^2));
q3 = atan2(s3, c3);

% Paso 4: hombro
q2 = atan2(v, u) - atan2(P.L2*sin(q3), P.L1 + P.L2*cos(q3));
q = [q1 q2 q3];

% Paso 5: limites articulares
[ok, motivo] = eezy_limites(q, P);
end
