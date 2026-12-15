function [T, Ts, p] = eezy_directa(q, P)
%EEZY_DIRECTA  Cinematica directa del EEZYbotARM.
%   [T, Ts, p] = eezy_directa(q, P)
%     q  : [q1 q2 q3] en radianes
%     T  : matriz total 0T4 (4x4)
%     Ts : matrices acumuladas 0T1, 0T2, 0T3, 0T4 (4x4x4)
%     p  : posicion del TCP [x; y; z] en metros
if nargin < 2, P = eezy_parametros(); end
DH = eezy_dh(q, P);
T = eye(4);
Ts = zeros(4, 4, 4);
for i = 1:4
    T = T * eezy_matriz_dh(DH(i,1), DH(i,2), DH(i,3), DH(i,4));
    Ts(:,:,i) = T;
end
p = T(1:3, 4);
end
